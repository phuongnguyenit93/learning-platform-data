# Android Gradle Plugin: Module, Build Type, Product Flavor, and Variant

## 1. Placing This Lesson in the Gradle Ecosystem

The **Android Gradle Plugin (AGP)** extends Gradle to build Android applications and libraries. Gradle handles the task graph, dependency resolution, incremental execution, build cache, and multi-project builds; AGP adds the Android SDK model, manifest merging, resources, DEX, APK/AAB/AAR packaging, signing, testing, and especially **build variants**.

A development team can use the same repository to produce a debug build for development, a release build for publishing, a feature-limited demo edition, and a full edition. Those configurations do not require four separate codebases. AGP generates **controlled combinations** from build types, product flavors, source sets, dependencies, and variant rules.

Four concepts that must be distinguished:

- **Module:** a Gradle project unit, such as `:app` or `:core`; declared with `include` in `settings.gradle`.
- **Build type:** how a product is built, typically `debug`/`release`, governing debuggability, shrinking, signing, and build-type-specific sources.
- **Product flavor:** an edition of the product, such as `demo`/`full`, `free`/`paid`, `us`/`eu`; each flavor belongs to a **flavor dimension**.
- **Build variant:** a combination of **one build type + one flavor from each dimension** of the same module, with its corresponding code, resources, dependencies, tasks, and artifacts.

### 1.1. After This Lesson, You Will Be Able To

1. Choose the right `com.android.application`, `com.android.library`, `java-library`, or dynamic-feature plugin per module.
2. Distinguish root project, module, source set, Android build variant, and Gradle variant-aware dependency.
3. Declare `namespace`, `applicationId`, `defaultConfig`, and `compileSdk`/`minSdk`/`targetSdk`.
4. Design `buildTypes`, `productFlavors`, `flavorDimensions`; count and name variants.
5. Understand source-set priority `variant > build type > flavor > main > library`.
6. Explain `applicationIdSuffix` and why `namespace`/Java package does not need to change with the app ID.
7. Know Gradle tasks `assembleDemoDebug`, `bundleFullRelease`, `testDemoDebugUnitTest`, and `connectedDemoDebugAndroidTest`.
8. Use `matchingFallbacks` and `missingDimensionStrategy` when an Android library has a different configuration from the app.
9. Understand `androidComponents.beforeVariants`/`onVariants` in modern AGP APIs.
10. Run a two-module Android project with **Gradle Groovy DSL and Java 17**, alongside a standalone Java 17 program producing exact stdout.
11. Diagnose AGP/Gradle/JDK/SDK mismatches, manifest/resource conflicts, duplicate Java classes, signing, and variant explosion.

**Note:** Because this is an Android build lesson, building an APK requires the Android SDK and dependencies; only the auxiliary Java CLI program runs via `javac`/`java` without the SDK. Versions chosen for examples are reproducible and do not claim to be the latest versions at all times.

## 2. Diagram of Modules and Variants

~~~text
Gradle build: variant-lab
  settings.gradle
    |
    +-- :app  (com.android.application)
    |      buildTypes: debug, release
    |      flavorDimensions: tier
    |      productFlavors: demo, full
    |      variants:
    |         demoDebug
    |         demoRelease
    |         fullDebug
    |         fullRelease
    |
    +-- :core (com.android.library)
           buildTypes: debug, release
           productFlavors: none
           library variants: debug, release

:app:demoDebug   --->  :core:debug
:app:demoRelease --->  :core:release
:app:fullDebug   --->  :core:debug
:app:fullRelease --->  :core:release
~~~

**Key point:** `demoDebug` is a **variant inside `:app`**, not a Gradle module named `:demoDebug`. `src/demoDebug` is a **source set**, also not an independent module.

### 2.1. Variant Count Formula

Suppose a module has \(B\) build types and \(n\) flavor dimensions, where the \(i\)-th dimension has \(F_i\) flavors:

\[
V = B \times \prod_{i=1}^{n} F_i
\]

If there are no product flavors, treat the product term as 1. For example:
- 2 build types, no flavors ⇒ **2 variants**.
- 2 build types × 2 flavors in dimension `tier` ⇒ **4 variants**.
- 3 build types × 2 `tier` flavors × 2 `region` flavors ⇒ **12 variants**.
- 2 build types × 3 tiers × 4 regions × 2 channels ⇒ **48 variants**.

This is the number of **product combinations before filtering**. If you use `androidComponents.beforeVariants` to disable certain combinations, the number of actually created variants decreases. Test components/tasks are not an additional build type added to the formula.

### 2.2. Naming Matrix for One Dimension

| Flavor / Build type | debug | release |
| --- | --- | --- |
| demo | `demoDebug` | `demoRelease` |
| full | `fullDebug` | `fullRelease` |

The name puts the flavor first and build type second, capitalizing the first letter of the build type: `demo` + `Debug` → `demoDebug`. With multiple dimensions, the name concatenates flavors in **dimension order**, followed by the build type.

## 3. Module Types in the Android Gradle Ecosystem

| Module | Plugin | Output or Role |
| --- | --- | --- |
| Android application | `com.android.application` | APK or Android App Bundle (AAB) |
| Android library | `com.android.library` | AAR containing Android Java/Kotlin code, resources, and manifest |
| Java-only library | `java-library` | JVM JAR, no Android resource processing |
| Dynamic Feature | `com.android.dynamic-feature` | Feature module attached to a base app in an Android App Bundle |
| Android test-only | `com.android.test` | Dedicated test module for standalone Android instrumentation cases |

**Product flavors differ from dynamic features:** a flavor chooses how to build the app; a dynamic feature is an Android module distributed via App Bundle. A flavor does not automatically make a feature dynamically downloadable from Google Play.

`settings.gradle` decides which Gradle projects exist. `app/build.gradle` decides the app's plugins and variants. `implementation project(':core')` is **a dependency edge**; it does not create `:core` if `settings` has not declared that module.

### 3.1. Android Plugin Is Not Like the Core Java Plugin

| Topic | `java`/`application` plugin | Android Gradle Plugin |
| --- | --- | --- |
| Artifact | JAR/JVM distribution | APK/AAB/AAR |
| Compile APIs | Java classpath/JDK | Android SDK APIs and Java/Kotlin compilers |
| Manifest/resources | No Android manifest/`R` | Manifest merger, `R`, resources/assets |
| Variants | `api`/runtime Java variants | Build type/flavor variants and dependencies |
| Tests | JVM tests | JVM unit tests and instrumentation tests |
| Install to Android | None | `install...` when device/emulator is connected |

**Do not additionally apply the `java` plugin to a `com.android.application` module just to compile Java.** AGP already provides Java source compilation and Android-specific tasks. A pure JVM `java-library` module can sit alongside Android modules, but it is not automatically treated as an Android library AAR.

## 4. Verified Sample Version Set

To avoid mixing APIs/DSLs from multiple plugin generations in one project, this lesson selects:

| Component | Version Used in Examples |
| --- | --- |
| Android Gradle Plugin | **8.9.2** |
| Gradle Wrapper | **8.11.1** |
| JVM running Gradle | **JDK 17** |
| Java source/bytecode target | **17** |
| Android compile SDK | **35** |
| Android target SDK | **35** |
| Android minimum SDK | **24** |
| Android SDK Build Tools | **35.0.0** |
| Unit testing | JUnit **4.13.2** |

According to the [AGP 8.9 release notes](https://developer.android.com/build/releases/agp-8-9-0-release-notes), AGP 8.9 requires at least Gradle **8.11.1**, JDK **17**, supports up to Android API **35**, and has patch release **8.9.2**. This is a **concrete version set for learning**, not a claim that AGP 8.9.2 is the latest Android plugin. When upgrading to AGP 9.x, read the [compatibility table](https://developer.android.com/build/releases/about-agp) and migration notes.

### 4.1. What Needs to Be Prepared?

- Android SDK **Platform 35** and Build Tools **35.0.0**, via Android Studio SDK Manager or `sdkmanager`.
- JDK 17 suitable for running the Gradle daemon.
- Gradle Wrapper 8.11.1 generated from a trusted Gradle distribution.
- Network or cache to fetch AGP from Google Maven and JUnit from Maven Central.
- Android emulator/device if you want to **run the UI**; no device is required to `assemble`.

Verify:

~~~bash
java -version
./gradlew --version
sdkmanager --list
~~~

Once Android command-line tools are installed:

~~~bash
sdkmanager "platforms;android-35" "build-tools;35.0.0"
~~~

SDK licenses must be accepted via Android Studio or command-line tools; do not mistake a build missing a license for a Java source error.

### 4.2. The Wrapper Must Actually Have Its Binary Files

The repository needs all of:

~~~text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
~~~

You can generate the Wrapper from a trusted Gradle installation on your setup machine:

~~~bash
gradle wrapper --gradle-version 8.11.1 --distribution-type bin
~~~

Typical `gradle/wrapper/gradle-wrapper.properties`:

~~~properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.11.1-bin.zip
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
~~~

The properties file **does not create** the scripts/JAR on its own. For CI/releases, add `distributionSha256Sum` from the **official checksum of the exact 8.11.1 `-bin` ZIP**, and validate the Wrapper JAR. Do not fabricate checksums or copy JARs from unknown sources.

### 4.3. Java Version ≠ Android API Version

- JVM 17 is the runtime executing Gradle/AGP.
- `sourceCompatibility`/`targetCompatibility=17` are the Java language/bytecode targets.
- `compileSdk 35` sets the Android APIs compiled against.
- `minSdk 24` is the lowest Android API the app declares support for.
- `targetSdk 35` affects OS behaviors the app opts into.
- Android Runtime is not desktop JVM 17; never assume every JDK 17 API exists on `minSdk 24` devices. Some APIs require core library desugaring or an appropriate minimum Android version.

## 5. `namespace`, `applicationId`, Java Package

In modern AGP:

~~~groovy
android {
    namespace 'dev.example.variantlab'

    defaultConfig {
        applicationId 'dev.example.variantlab'
    }
}
~~~

**`namespace`** is the namespace of generated Android `R` and `BuildConfig` classes. **`applicationId`** is the identity of the installed or published app on a device. **Java package** is the package declaration of classes, which can align with `namespace` for convenience, while `applicationId` may differ.

For example, `demo` appends `.demo` and `debug` appends `.debug`:

~~~text
Application ID for variant demoDebug: dev.example.variantlab.demo.debug
Java package for MainActivity:       dev.example.variantlab
Generated BuildConfig namespace:     dev.example.variantlab
~~~

Do not change Java `package` names to match every `applicationIdSuffix`. An Android library module declares `namespace` and does not use `applicationId` like an application module. In AGP 8.x, declare `namespace` in Gradle DSL; do not rely on `package` in `AndroidManifest.xml` from older project templates.

## 6. Complete Lab: Java 17 Android App with Four Variants and Shared Library

We create repository `variant-lab` containing:
- `:app` Android application with `debug`/`release` and `demo`/`full`.
- `:core` Android library with only `debug`/`release`, providing Java class `GreetingFormatter`.
- `MainActivity` displaying `BuildConfig.FLAVOR`, `BuildConfig.BUILD_TYPE`, and merged resources.
- `app_name` varying by flavor/variant, `channel_name` varying by build type.
- JUnit 4 local tests in `:core`.
- Standalone `tools/VariantMatrix.java` printing the exact 4 variant names.

### 6.1. Directory Tree

~~~text
variant-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── app/
│   ├── build.gradle
│   └── src/
│       ├── main/
│       │   ├── AndroidManifest.xml
│       │   ├── java/dev/example/variantlab/MainActivity.java
│       │   └── res/values/strings.xml
│       ├── demo/res/values/strings.xml
│       ├── full/res/values/strings.xml
│       ├── debug/res/values/strings.xml
│       └── demoDebug/res/values/strings.xml
├── core/
│   ├── build.gradle
│   └── src/
│       ├── main/
│       │   ├── AndroidManifest.xml
│       │   └── java/dev/example/core/GreetingFormatter.java
│       └── test/java/dev/example/core/GreetingFormatterTest.java
└── tools/
    └── VariantMatrix.java
~~~

Kotlin/AndroidX/Compose are not needed for this project. Omitting `src/release/res` or `src/fullDebug/res` is completely valid because they are **optional**; AGP uses whichever source sets exist.

### 6.2. Root `settings.gradle`

~~~groovy
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = 'variant-lab'
include ':app', ':core'
~~~

- `pluginManagement.repositories` resolves AGP plugin implementation/marker metadata; `google()` is essential.
- `dependencyResolutionManagement.repositories` serves libraries such as JUnit.
- `RepositoriesMode.FAIL_ON_PROJECT_REPOS` prevents individual modules from adding repositories outside source policy.
- `include` creates two Gradle modules, not the Android variants.

### 6.3. Root `build.gradle`

~~~groovy
plugins {
    id 'com.android.application' version '8.9.2' apply false
    id 'com.android.library' version '8.9.2' apply false
}
~~~

`apply false` pins plugin versions at the root without applying Android app/library plugins to the root project. `:app` and `:core` each apply their own plugin in their module build file.

### 6.4. `app/build.gradle` — Runnable Groovy DSL

~~~groovy
plugins {
    id 'com.android.application'
}

android {
    namespace 'dev.example.variantlab'
    compileSdk 35

    defaultConfig {
        applicationId 'dev.example.variantlab'
        minSdk 24
        targetSdk 35
        versionCode 1
        versionName '1.0'
    }

    buildFeatures {
        buildConfig true
    }

    buildTypes {
        debug {
            applicationIdSuffix '.debug'
            versionNameSuffix '-debug'
            debuggable true
        }

        release {
            minifyEnabled false
        }
    }

    flavorDimensions 'tier'

    productFlavors {
        demo {
            dimension 'tier'
            applicationIdSuffix '.demo'
            versionNameSuffix '-demo'
        }

        full {
            dimension 'tier'
        }
    }

    compileOptions {
        sourceCompatibility JavaVersion.VERSION_17
        targetCompatibility JavaVersion.VERSION_17
    }
}

dependencies {
    implementation project(':core')
}
~~~

**Design explanation:**

1. `com.android.application` creates app variants and the APK/AAB pipeline.
2. `namespace` is the namespace of generated Android code; it does not change when `applicationIdSuffix` changes.
3. `compileSdk 35` uses SDK 35 during compilation; `minSdk 24` and `targetSdk 35` have different meanings.
4. `defaultConfig` supplies defaults for flavors/variants.
5. `buildConfig true` ensures `BuildConfig` is generated when code reads `BuildConfig.FLAVOR`/`BUILD_TYPE`. AGP 8.x can disable generation by default, so declare it explicitly.
6. `debug` has ID suffix `.debug` and label `-debug`.
7. `release` keeps `minifyEnabled false` for the lab; this is not a recommendation for every production app.
8. `flavorDimensions 'tier'` groups flavors into one dimension.
9. `demo` appends ID suffix `.demo`; `full` inherits the base app ID.
10. `compileOptions` selects Java 17 source/bytecode; it does not replace Android `compileSdk`.
11. `implementation project(':core')` lets app code call library Java classes and lets AGP pick the matching library variant.
12. The lab has no release signing config; **release artifacts are not signed for distribution**. Debug builds are normally signed by AGP with a debug keystore.

### 6.5. `core/build.gradle`

~~~groovy
plugins {
    id 'com.android.library'
}

android {
    namespace 'dev.example.core'
    compileSdk 35

    defaultConfig {
        minSdk 24
    }

    compileOptions {
        sourceCompatibility JavaVersion.VERSION_17
        targetCompatibility JavaVersion.VERSION_17
    }
}

dependencies {
    testImplementation 'junit:junit:4.13.2'
}
~~~

`:core` builds an Android library AAR, not an installable APK. It has `debug` and `release` library variants. Because it has no `tier` flavor dimension, the library does not need to generate `demoDebug`/`fullRelease`. App variants still resolve the appropriate library build type. JUnit is used for `core/src/test`, not packaged into the Android APK.

### 6.6. `core/src/main/AndroidManifest.xml`

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android" />
~~~

The Android library has a minimal manifest, with `namespace` declared in Gradle DSL.

### 6.7. `core/src/main/java/dev/example/core/GreetingFormatter.java`

~~~java
package dev.example.core;

public final class GreetingFormatter {

    private GreetingFormatter() {
    }

    public static String label(String flavor, String buildType) {
        return "Variant: " + flavor + "/" + buildType;
    }
}
~~~

This is Java code independent of Android SDK APIs; when used by the app, it is compiled and packaged as part of the library dependency.

### 6.8. `core/src/test/java/dev/example/core/GreetingFormatterTest.java`

~~~java
package dev.example.core;

import static org.junit.Assert.assertEquals;

import org.junit.Test;

public final class GreetingFormatterTest {

    @Test
    public void rendersDebug() {
        assertEquals(
            "Variant: demo/debug",
            GreetingFormatter.label("demo", "debug")
        );
    }

    @Test
    public void rendersRelease() {
        assertEquals(
            "Variant: full/release",
            GreetingFormatter.label("full", "release")
        );
    }
}
~~~

Two local JVM unit tests that do not need an emulator, though they require an Android project configured with a matching AGP/SDK and resolved JUnit dependency.

### 6.9. `app/src/main/AndroidManifest.xml`

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application
        android:label="@string/app_name"
        android:allowBackup="false"
        android:theme="@android:style/Theme.Material.Light.NoActionBar">
        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
~~~

`android:exported="true"` is declared for the Activity with a launcher intent filter on modern target Android versions. The manifest does not need `package` in place of `namespace`. `@string/app_name` comes from the merged resources of the variant being built.

### 6.10. `app/src/main/java/dev/example/variantlab/MainActivity.java`

~~~java
package dev.example.variantlab;

import android.app.Activity;
import android.os.Bundle;
import android.widget.TextView;

import dev.example.core.GreetingFormatter;

public final class MainActivity extends Activity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        String variant = GreetingFormatter.label(
            BuildConfig.FLAVOR,
            BuildConfig.BUILD_TYPE
        );

        TextView textView = new TextView(this);
        textView.setText(
            variant + "\n"
                + getString(R.string.app_name) + "\n"
                + getString(R.string.channel_name)
        );
        textView.setTextSize(20);
        textView.setPadding(32, 48, 32, 48);
        setContentView(textView);
    }
}
~~~

- `BuildConfig.FLAVOR` selects `demo` or `full`.
- `BuildConfig.BUILD_TYPE` selects `debug` or `release`.
- `GreetingFormatter.label` from `:core` returns testable text.
- `R.string.app_name` and `R.string.channel_name` reflect resource overlays.
- The result displayed in the Android UI **is not stdout from Java `main`**.

### 6.11. Shared Resource File `app/src/main/res/values/strings.xml`

~~~xml
<resources>
    <string name="app_name">Variant Lab</string>
    <string name="channel_name">Production</string>
</resources>
~~~

### 6.12. Flavor `app/src/demo/res/values/strings.xml`

~~~xml
<resources>
    <string name="app_name">Demo Variant Lab</string>
</resources>
~~~

### 6.13. Flavor `app/src/full/res/values/strings.xml`

~~~xml
<resources>
    <string name="app_name">Full Variant Lab</string>
</resources>
~~~

### 6.14. Build Type `app/src/debug/res/values/strings.xml`

~~~xml
<resources>
    <string name="channel_name">Development</string>
</resources>
~~~

### 6.15. Variant `app/src/demoDebug/res/values/strings.xml`

~~~xml
<resources>
    <string name="app_name">Demo Debug Lab</string>
</resources>
~~~

The same resource key `app_name` appears in `main`, `demo`, and `demoDebug`. **This is a valid overlay** because AGP defines priority across source sets. Do not place a duplicate Java class in multiple participating source sets expecting it to overlay like resources.

### 6.16. Expected UI of Each App Variant

| Variant | Line 1 | Line 2 (`app_name`) | Line 3 (`channel_name`) |
| --- | --- | --- | --- |
| `demoDebug` | `Variant: demo/debug` | `Demo Debug Lab` | `Development` |
| `demoRelease` | `Variant: demo/release` | `Demo Variant Lab` | `Production` |
| `fullDebug` | `Variant: full/debug` | `Full Variant Lab` | `Development` |
| `fullRelease` | `Variant: full/release` | `Full Variant Lab` | `Production` |

These are **three lines of `TextView` content**, not a full UI layout screenshot or Gradle console output. Release variants only run on a device when the APK is properly signed/packaged.

### 6.17. Application ID of Each Variant

| Variant | Application ID After Packaging |
| --- | --- |
| `demoDebug` | `dev.example.variantlab.demo.debug` |
| `demoRelease` | `dev.example.variantlab.demo` |
| `fullDebug` | `dev.example.variantlab.debug` |
| `fullRelease` | `dev.example.variantlab` |

AGP appends the flavor suffix **before** the build type suffix. Distinct IDs allow properly signed editions of the app to coexist side by side on a device. Do not confuse differing IDs with `MainActivity` needing to change its Java package.

## 7. Running Gradle Tasks for Each Variant

Once JDK 17 / SDK 35 / Wrapper 8.11.1 are ready:

~~~bash
./gradlew --version
./gradlew :app:tasks --all
./gradlew :app:assembleDemoDebug
./gradlew :app:assembleDemoRelease
./gradlew :app:assembleFullDebug
./gradlew :app:assembleFullRelease
./gradlew :app:bundleFullRelease
./gradlew :core:testDebugUnitTest
~~~

Explanation:

| Task | Function |
| --- | --- |
| `:app:assembleDemoDebug` | Builds `demoDebug` APK |
| `:app:assembleFullRelease` | Builds `fullRelease` APK, signing per config |
| `:app:bundleFullRelease` | Builds `fullRelease` Android App Bundle |
| `:app:assembleDebug` | Aggregates enabled debug app variants |
| `:app:assembleRelease` | Aggregates enabled release app variants |
| `:app:assemble` | Lifecycle assemble across AGP variants |
| `:app:installDemoDebug` | Installs debug APK on compatible device/emulator |
| `:core:testDebugUnitTest` | Runs JUnit 4 local tests for library debug |
| `:app:testDemoDebugUnitTest` | Runs local unit tests for the app variant if test sources exist |

The Android Studio Build Variants window selects the active variant for IDE Run/Debug. Selecting a variant in the IDE does not create a new Gradle module; the command line can still build other variants via their task names.

### 7.1. Building Needs No Device, Installing Needs a Device

~~~bash
./gradlew :app:assembleDemoDebug
adb devices
./gradlew :app:installDemoDebug
~~~

`assembleDemoDebug` compiles/packages the APK on the build machine. `installDemoDebug` requires ADB to see a matching Android device/emulator. If `adb devices` is empty, do not conclude the source code or Gradle plugin is broken.

### 7.2. Output Artifacts and Paths

Output APKs/AABs/AARs typically reside under:

~~~text
app/build/outputs/apk/demo/debug/
app/build/outputs/apk/full/release/
app/build/outputs/bundle/fullRelease/
core/build/outputs/aar/
~~~

Exact filenames can vary by AGP version, signing, output metadata, and plugins. **Do not hardcode** a guessed APK filename in release automation; retrieve it from build output metadata or the Android Components Artifacts API when writing plugins.

### 7.3. Release Is Not Automatically Publishable

The lab configures no release keystore, so `assembleFullRelease` passing **does not** prove a signed release APK is ready to upload to Play. Debug signing is typically generated automatically by AGP; release signing needs protected keys/passwords, approvals, and Play compliance. Never use debug keys for production.

## 8. Standalone Java 17: Printing the Matrix with Exact Stdout

Android's `MainActivity` has no desktop JVM `public static void main`. To verify the variant formula with Java 17 without needing the Android SDK, create `tools/VariantMatrix.java`:

~~~java
public final class VariantMatrix {

    private VariantMatrix() {
    }

    public static void main(String[] args) {
        String[] flavors = {"demo", "full"};
        String[] types = {"debug", "release"};

        for (String flavor : flavors) {
            for (String type : types) {
                String variant = flavor
                    + Character.toUpperCase(type.charAt(0))
                    + type.substring(1);
                System.out.println(variant);
            }
        }
    }
}
~~~

On Linux/macOS:

~~~bash
mkdir -p out
javac --release 17 -encoding UTF-8 -d out tools/VariantMatrix.java
java -cp out VariantMatrix
~~~

On Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Path out -Force | Out-Null
javac --release 17 -encoding UTF-8 -d out tools/VariantMatrix.java
java -cp out VariantMatrix
~~~

**Exact stdout in line order:**

~~~text
demoDebug
demoRelease
fullDebug
fullRelease
~~~

The program simulates the naming with two Java loops rather than querying AGP. `mkdir -p out` or PowerShell `New-Item` ensures the output directory exists before `javac -d out`. On Windows, `println` may emit CRLF rather than LF, while the content and order of the four lines remain identical.

**Distinction:**
- `java -cp out VariantMatrix`: Java 17 CLI stdout, requires no Android SDK.
- `./gradlew :app:assembleDemoDebug`: Android packaging, does not print the four Java CLI lines.
- Android `MainActivity`: renders UI `TextView` on a device, not CLI stdout.

## 9. Build Type: Build Conditions, Debug, and Release

AGP creates `debug` and `release` build types by default. They can be customized:

~~~groovy
android {
    buildTypes {
        debug {
            debuggable true
            applicationIdSuffix '.debug'
        }
        release {
            minifyEnabled true
        }
    }
}
~~~

**This is a replacement snippet**, not verbatim from the lab since the lab sets `minifyEnabled false`. When enabling shrinking/minification, verify R8 rules, reflection, resources, and regression tests.

Build-type-specific concerns:
- `debuggable` and debug signing for development.
- Release signing/ProGuard/R8 when configuring production.
- `applicationIdSuffix`/`versionNameSuffix`.
- Source sets `src/debug`/`src/release`.
- Dependencies `debugImplementation`/`releaseImplementation`.
- Different manifest placeholders/resources per environment.

### 9.1. Creating a `staging` Build Type

An app needing QA staging can add:

~~~groovy
android {
    buildTypes {
        debug {}
        release {}
        staging {
            initWith debug
            applicationIdSuffix '.staging'
            versionNameSuffix '-staging'
            matchingFallbacks = ['debug']
        }
    }
}
~~~

This example is an **extension**; do not paste a second block alongside the lab block without merging them. When the app has `demo`/`full` and 3 build types, the variant count is **2 × 3 = 6**:

~~~text
demoDebug
demoRelease
demoStaging
fullDebug
fullRelease
fullStaging
~~~

`matchingFallbacks` lets the app's `staging` pick the library's `debug` when `:core` only has `debug`/`release`. `initWith debug` can also inherit debug signing/debuggable settings: **staging does not mean a production-hardened release**.

### 9.2. Do Not Put Secrets in `BuildConfig`

Putting an API token in `buildConfigField` or `resValue` packages it into the APK; obfuscation does not make it secret. Keep secrets on the server, enforce authorization on the backend, and ship only appropriate public configuration.

## 10. Product Flavors and Flavor Dimensions

One dimension with two flavors:

~~~groovy
android {
    flavorDimensions 'tier'

    productFlavors {
        demo {
            dimension 'tier'
            applicationIdSuffix '.demo'
        }
        full {
            dimension 'tier'
        }
    }
}
~~~

Flavors can influence version names, app IDs, resources, feature-specific sources, dependencies, manifest placeholders, and configuration. `defaultConfig` sets defaults; flavor-specific values can override corresponding defaults.

### 10.1. Two Dimensions

~~~groovy
android {
    flavorDimensions 'tier', 'region'

    productFlavors {
        demo { dimension 'tier' }
        full { dimension 'tier' }
        eu { dimension 'region' }
        us { dimension 'region' }
    }
}
~~~

With `debug`/`release`, there are eight variants:

~~~text
demoEuDebug
demoEuRelease
demoUsDebug
demoUsRelease
fullEuDebug
fullEuRelease
fullUsDebug
fullUsRelease
~~~

**There is no** variant combining both `demo` and `full` because they belong to the same dimension. The order `tier` then `region` governs name ordering and source-set priority across dimensions.

### 10.2. Source Sets with Multiple Dimensions

You can use:
- `src/main` for common code/resources.
- `src/demo` and `src/eu` for individual flavors.
- `src/demoEu` for the flavor combination.
- `src/demoEuDebug` for the full variant.
- `src/debug` for the build type.

When two dimensions exist, `src/demoDebug` **does not fully represent** a variant, because the `region` dimension is missing. Structure source sets to match the actual model rather than copying names from a single-dimension project.

### 10.3. Variant Explosion

Because variant counts grow multiplicatively, IDE sync and CI matrices can slow down. Before adding another dimension:
1. Do you genuinely need different code/resources/APKs?
2. Can runtime/server configuration replace a compile-time variant?
3. Are there unsupported combinations to filter out via `beforeVariants`?
4. Does CI cover the released variants?
5. Have APK IDs, resource conflicts, library matching, and signing been checked across all combinations?

Do not create product flavors merely to set an environment variable with no real build difference.

## 11. Source Sets, Overlays, and Merge Precedence

Android source sets typically include:

| Source Set | Scope |
| --- | --- |
| `src/main` | All variants |
| `src/debug` | `debug` build type |
| `src/release` | `release` build type |
| `src/demo` | `demo` flavor |
| `src/full` | `full` flavor |
| `src/demoDebug` | `demoDebug` variant (single dimension) |
| `src/test` | Local JVM unit tests |
| `src/androidTest` | Device/emulator instrumentation tests |

### 11.1. Precedence for `demoDebug`

~~~text
Highest      src/demoDebug/
             src/debug/
             src/demo/
             src/main/
Lowest       Android library dependencies
~~~

Android docs confirm: **variant > build type > product flavor > main source set > library**. With multiple dimensions, combined-flavor source sets take higher precedence than individual flavors; dimensions declared earlier take higher precedence.

### 11.2. Resource Overlay

In the lab:
- `app_name` in `main` is `Variant Lab`.
- `app_name` in `demo` is `Demo Variant Lab`.
- `app_name` in `demoDebug` is `Demo Debug Lab`.

`demoDebug` resolves to `Demo Debug Lab`; `demoRelease` resolves to `Demo Variant Lab`; `fullDebug` resolves to `Full Variant Lab`. This is intentional resource precedence.

If two resource directories **with equal priority in the same source set** define the same resource, AGP reports a conflict rather than picking one silently. Do not confuse that with overrides between source sets of distinct priority.

### 11.3. Java Classes Do Not Overlay Under Resource Rules

Two files defining the same fully-qualified Java class in `src/main/java` and `src/debug/java` both participate in the `debug` variant, causing a **duplicate class** error. Never put the same class name in `main` and `debug` assuming `debug` overrides `main`. When different implementations are needed, keep the interface/common API in `main` and put implementations in **mutually exclusive** source sets like `debug`/`release`.

### 11.4. Manifest Merging

App main/flavor/build type/variant manifests and library manifests are merged with priority mirroring source sets. `Manifest merger failed` errors can stem from conflicting attributes, missing `android:exported`, or unresolved placeholders. Inspect the merged manifest and manifest merger reports for the **exact variant**; do not blindly apply broad `tools:replace` or strip security-sensitive attributes just to pass the build.

### 11.5. Assets, Resource Qualifiers, and Runtime

`res/values-vi`, `drawable-hdpi`, and `layout-land` are Android **runtime resource qualifiers**, not flavors. Flavor `eu` can ship resources for multiple languages/screen densities; the Android runtime selects the matching qualifier on the device after the APK is built.

## 12. Variant-Aware Dependencies Between App and Library

Gradle/AGP does not pick a library file arbitrarily. It matches **consumer attributes** against **producer variants** across build type, flavors, and other attributes.

In the lab:
- `:app:demoDebug` selects `:core:debug`.
- `:app:fullDebug` selects `:core:debug`.
- `:app:demoRelease` selects `:core:release`.
- `:app:fullRelease` selects `:core:release`.

The library has no `tier` flavor dimension, so the app's `tier` needs no matching dimension on the library. If the library shares the dimension with different flavor names, AGP needs an explicit matching strategy.

### 12.1. `matchingFallbacks`: App Needs a Build Type Missing in Library

Example: app has `staging`, library has `debug`/`release`:

~~~groovy
android {
    buildTypes {
        staging {
            initWith debug
            matchingFallbacks = ['debug', 'release']
        }
    }
}
~~~

AGP tries fallbacks in order **when the producer lacks an exact `staging`**. If the library has a compatible `staging`, the exact match takes priority. Fallbacks resolve intentional mismatches, not arbitrary errors in the dependency graph.

### 12.2. `matchingFallbacks` for Product Flavors in the Same Dimension

Suppose the app has `demo`/`full` in dimension `tier`, while a library has `trial`/`full` in dimension `tier`. The app's `demo` cannot find a `demo` flavor in the library:

~~~groovy
android {
    flavorDimensions 'tier'
    productFlavors {
        demo {
            dimension 'tier'
            matchingFallbacks = ['trial', 'full']
        }
        full {
            dimension 'tier'
        }
    }
}
~~~

**This is an alternative snippet** for projects using a `trial`/`full` library; do not paste it into the lab where `:core` has no product flavors. Flavor fallbacks must be placed on the **product flavor to match**, not inside `defaultConfig`.

### 12.3. `missingDimensionStrategy`: Library Has a Dimension Missing in App

For example, a library adds dimension `minApi` with `minApi21`/`minApi24`, while the app declares no such dimension:

~~~groovy
android {
    defaultConfig {
        missingDimensionStrategy 'minApi', 'minApi24'
    }
}
~~~

The app instructs AGP which library flavor to pick for the missing dimension. This strategy can be overridden per app flavor. Do not use `matchingFallbacks` to fix a **missing dimension**, as the two mechanisms address different conditions.

### 12.4. Scoped Dependency Configurations

| Name | Meaning |
| --- | --- |
| `implementation` | Shared dependency across all variants |
| `debugImplementation` | Dependency for `debug` build types |
| `releaseImplementation` | Dependency for `release` |
| `demoImplementation` | Dependency for `demo` flavors |
| `demoDebugImplementation` | Dependency for `demoDebug` variant |
| `testImplementation` | Local JVM unit tests |
| `androidTestImplementation` | Instrumentation tests |

Availability/names depend on the module/AGP version. For a debugging library needed only in debug builds, declare a debug-scoped dependency rather than generic `implementation` so tooling is not pulled into release.

### 12.5. Inspecting the Resolved Classpath

~~~bash
./gradlew :app:dependencies --configuration demoDebugRuntimeClasspath
./gradlew :app:dependencies --configuration fullReleaseRuntimeClasspath
./gradlew :app:tasks --all
~~~

When seeing `No matching variant`, read the **consumer attributes and producer variants** in the error message rather than guessing. Avoid running `dependencyInsight` for a dependency **absent from that configuration**: in the lab, JUnit is only in `:core` `testImplementation`, not `:app` `demoDebug` runtime.

## 13. Modern Android Components Variant API

When you need to customize variant creation beyond the DSL, AGP provides `androidComponents`:

~~~text
android {} DSL
     |
     +--> androidComponents.finalizeDsl()
     |
     +--> androidComponents.beforeVariants()
     |         adjust builder / enable or disable variant
     |
     +--> AGP creates Variant objects
     |
     +--> androidComponents.onVariants()
     |         properties, providers, artifacts
     |
     +--> tasks and artifacts pipeline
~~~

The modern API favors lazy providers/artifact wiring, reducing reliance on internal task names. In modern AGP, legacy `applicationVariants.all` and `variantFilter` are deprecated/removed along the migration roadmap; do not build new plugins on those legacy hooks.

### 13.1. `beforeVariants`: Disabling `demoRelease`

**Standalone addition** at the end of `app/build.gradle`:

~~~groovy
androidComponents {
    beforeVariants(selector().withName('demoRelease')) { builder ->
        builder.enable = false
    }
}
~~~

With this snippet active, AGP stops creating `demoRelease` as a regular product variant. Four variants become **demoDebug, fullDebug, fullRelease**. Task `:app:assembleDemoRelease` may disappear. **Do not add this snippet before running the four-variant baseline** if you want to verify the original lab outputs.

### 13.2. `onVariants`: Lazy Observation and Configuration

~~~groovy
androidComponents {
    onVariants(selector().withBuildType('debug')) { variant ->
        logger.lifecycle(
            'Configured Android variant: ' + variant.name
        )
    }
}
~~~

The callback logs during **configuration**, not as application stdout and not as proof the APK built. In production custom plugins, use AGP public Sources/Artifacts APIs and Gradle Providers instead of `afterEvaluate` or looking up internal task instances by name.

### 13.3. `finalizeDsl`

Use when a convention plugin needs to adjust part of the DSL before AGP locks it to create variants. If you only declare static build types/flavors, `android {}` is enough. Do not turn a simple configuration task into a complex plugin extension unnecessarily.

### 13.4. AGP 9.x Compatibility Warning

Modern AGP continually evolves APIs. Especially when upgrading AGP 8.x to 9.x, consult the [AGP DSL/API migration roadmap](https://developer.android.com/build/releases/gradle-plugin-roadmap): many legacy `BaseVariant`/task access APIs are no longer supported. Never copy old plugin code into a newer AGP without running compatibility tests.

## 14. `BuildConfig` and Variant-Specific Configuration

The lab uses generated `BuildConfig.FLAVOR` and `BuildConfig.BUILD_TYPE`. To add a public edition label:

~~~groovy
android {
    buildFeatures {
        buildConfig true
    }

    productFlavors {
        demo {
            dimension 'tier'
            buildConfigField 'String', 'EDITION_NAME', '"demo"'
        }
        full {
            dimension 'tier'
            buildConfigField 'String', 'EDITION_NAME', '"full"'
        }
    }
}
~~~

This is an **advanced snippet** that must be merged into the existing `flavorDimensions 'tier'`/`productFlavors`, not used as a standalone `build.gradle`. The inner quotes in `'"demo"'` matter so generated Java contains the string literal `"demo"`.

**Never store secrets** in `BuildConfig`, XML resources, manifest placeholders, or compiled Java constants: anyone with the APK can extract them. Different flavors do not create paywall security on their own; server-side authorization is required.

## 15. Test Variants: Local JVM and Android Instrumentation

### 15.1. Local JVM Unit Tests

`src/test/java` holds tests executed on the host JVM. Tasks look like:

~~~bash
./gradlew :core:testDebugUnitTest
./gradlew :app:testDemoDebugUnitTest
~~~

In the lab, `:core` defines two real tests, whereas `:app` has no test sources. Thus the app unit-test task can report `NO-SOURCE` or run zero tests, and such a "passing" task **does not prove** `MainActivity` was tested.

### 15.2. Instrumentation Tests

`src/androidTest/java` holds tests requiring an Android device/emulator and instrumentation runner (typically AndroidX Test). For a debug app variant, tasks look like:

~~~bash
./gradlew :app:connectedDemoDebugAndroidTest
~~~

**The baseline lab has no AndroidX Test/runner or `androidTest` sources**, so this command is an extension guide rather than an existing runnable test. You must add a test runner/dependencies and a real connected device. AGP typically defaults instrumentation tests to the `debug` build type; do not assume every `release`/`staging` variant automatically has connected tests.

### 15.3. Variant-Specific Test Source Sets

You can have `src/testDemoDebug/java` or `src/androidTestDemoDebug/java` per variant/source-set support. Check the Gradle/AGP task list and `sourceSet` model for your version. Do not point multiple source sets at the exact same content root expecting Android Studio/Gradle to allow it arbitrarily.

## 16. APK, AAB, AAR, and Signing

| Artifact | Example Task | Purpose |
| --- | --- | --- |
| APK | `:app:assembleDemoDebug` | Installable Android package if properly signed |
| Release APK | `:app:assembleFullRelease` | Release package; separate signing required |
| AAB | `:app:bundleFullRelease` | Android App Bundle for distribution |
| AAR | `:core:assembleRelease` | Android library artifact |
| Reports | `:core:testDebugUnitTest` | Unit test results |

**An AAB cannot be installed directly via `adb install` like an APK.** Android App Bundles are processed via Play/`bundletool` to distribute APKs. For production releases, signing keys/passwords/CI identities must be protected, never committed to build scripts or placed in `BuildConfig`.

### 16.1. Debug Key vs Release Key

Debug builds are normally signed by AGP with a debug keystore convenient for dev. The lab's release build has no `signingConfigs`, so `assembleFullRelease` passing **does not** mean the artifact is ready for Play upload or device installation. Never use a debug key to ship production releases.

### 16.2. CI Matrix

- Pull Request: debug builds, unit tests, and lint for representative variants.
- Nightly: all key flavors/build types, especially combinations with dedicated sources/resources.
- Release: bundle/sign trusted `fullRelease`, verify upload metadata and target API requirements.
- Device tests: run only when emulators/devices and instrumentation runners are provisioned.

A passing `demoDebug` build does not guarantee `fullRelease` passes, because source sets, manifests, R8/dependencies/signing may differ. Balance coverage and cost rather than reflexively building every large combination.

## 17. Android Studio and Gradle CLI

In Android Studio:
1. Import the project using the pinned Gradle Wrapper/AGP.
2. Sync so the IDE reads the module/variant model.
3. Open the **Build Variants** tool window.
4. Select `demoDebug` or `fullDebug` for `:app`.
5. Run/Debug on a device/emulator when ready.
6. Verify which source code/resources the IDE activates per selected variant.

**Sync differs from `assemble`:** Sync builds the Gradle/Android IDE model without necessarily creating an APK. Terminal `./gradlew :app:assembleDemoDebug` is an explicit build; the IDE may use a different Gradle JVM than terminal `JAVA_HOME`, so check both when an error occurs only on one side.

## 18. Layered Troubleshooting

### 18.1. `com.android.application` Plugin Not Found

**Symptom:** `Plugin [id: 'com.android.application'] was not found`.

**Check:** Does `pluginManagement.repositories` include `google()`, is the AGP version correct, and are Gradle offline/network/proxy settings working? `repositories { mavenCentral() }` in the app module does not replace the Google plugin repository.

### 18.2. AGP Requires JDK 17

Check:

~~~bash
java -version
./gradlew --version
~~~

AGP 8.9 requires JDK 17 to run Gradle. If the IDE uses JDK 11 while the terminal uses JDK 17, the build may fail only inside the IDE. Java compiler `sourceCompatibility` does not change the daemon JVM. Inspect IDE Gradle JVM, `JAVA_HOME`, and `org.gradle.java.home` if set.

### 18.3. AGP/Gradle Version Mismatch

AGP 8.9.2 with a Wrapper older than Gradle 8.11.1 can fail when applying the plugin. Consult the exact [AGP compatibility table](https://developer.android.com/build/releases/about-agp). Upgrade AGP/Gradle in sync via PRs/tests rather than changing a single number in root `build.gradle`.

### 18.4. Android SDK Platform Not Found

**Symptom:** `Failed to find Platform SDK with path: platforms;android-35` or missing SDK 35 error.

**Fix:** Use SDK Manager to install `platforms;android-35` and matching Build Tools; verify SDK location (`ANDROID_HOME`/`local.properties`). `compileSdk 35` is not JDK 35 or Gradle 35.

### 18.5. `Namespace not specified`

An Android module is missing `namespace` on AGP 8+. Declare `namespace` individually for app/library; do not substitute `applicationId`. Avoid legacy manifest `package` attributes as a workaround.

### 18.6. Flavor Missing Dimension

**Symptom:** `All flavors must now belong to a named flavor dimension`.

**Fix:** Declare `flavorDimensions 'tier'` and `dimension 'tier'` inside each required flavor. `tier` differs from `tiers`; Gradle does not auto-correct typos.

### 18.7. `No matching variant` / `Ambiguous variant selection`

**Cause:** Consumer app variant attributes do not match producer library variants: `staging` vs `debug`/`release`, differing flavor names in the same dimension, or a library dimension missing in the app.

**Fix:** Read the log listing consumer attributes and producer variants. Use `matchingFallbacks` for the matching build type/flavor or `missingDimensionStrategy` for the missing dimension. Never remove the dependency just to make the build green temporarily.

### 18.8. `Duplicate class`

Java/Kotlin classes share the same fully-qualified name across source sets participating in the same variant or overlapping dependencies. Do not apply resource overlay rules to Java sources; fix the code layout or dependency graph.

### 18.9. Resource Merge Conflict

Two resource folders of equal priority define the same resource, or `sourceSets` are mapped overlappingly. Inspect merged resources and conflict reports. `demoDebug` overriding `demo`/`main` for `app_name` is valid because their priorities differ.

### 18.10. `Manifest merger failed`

Check `android:exported`, component names, permissions, placeholders, and merge source priorities. Do not apply sweeping `tools:replace` directives just to get past errors; identify which source manifest defines the conflicting attribute.

### 18.11. `BuildConfig cannot be resolved`

`buildFeatures.buildConfig` may be disabled or the class was generated in another namespace. Enable `buildConfig true` in the right module and check the Java import namespace. Do not import the library's `BuildConfig` when you want app variant fields.

### 18.12. Task `assembleDemoDebug` Not Found

Possible wrong module/name, missing flavor/dimension declaration, variant disabled via `beforeVariants`, or build configuration failure. Run:

~~~bash
./gradlew :app:tasks --all
~~~

Rely on the actual model rather than guessing task names from another project.

### 18.13. `installDemoDebug` Fails Even Though `assemble` Passes

Possible missing device/emulator, unauthorized/offline ADB, device API below `minSdk`, or missing SDK components. Check `adb devices` and the target device; building the app requires no device.

### 18.14. Unsigned Release Artifact

`assembleFullRelease` may produce an unsigned output. Release jobs need a keystore/Play signing workflow, avoiding signing passwords/keys in source; never hardcode APK names guessed from a single AGP version.

### 18.15. Too Many Variants Slow Down Sync/Builds

Variant counts grow multiplicatively; AGP must configure many components/tasks. Cut unnecessary dimensions, disable unsupported variants via `beforeVariants`, use lazy providers, and pick an appropriate CI test matrix. Do not use legacy eager `applicationVariants.all` in new plugins.

## 19. Exercises with Solutions

### Exercise 1 — Module or Variant?

**Q:** `:app` has variant `demoDebug`. Is `demoDebug` a separate Gradle module?

**Answer:** No. `:app` is the Gradle project/module; `demoDebug` is one of its variants.

### Exercise 2 — Formula

**Q:** How many variants do two build types and three flavors in one dimension create?

**Answer:** \(2 \times 3 = 6\).

### Exercise 3 — Two Dimensions

**Q:** How many variants do `debug`/`release` × `demo`/`full` × `eu`/`us` create?

**Answer:** \(2 \times 2 \times 2 = 8\), for example `demoEuDebug`.

### Exercise 4 — Selecting Flavors

**Q:** Can one variant contain both `demo` and `full` from the same `tier` dimension?

**Answer:** No; each dimension selects exactly one flavor.

### Exercise 5 — `defaultConfig`

**Q:** `minSdk 24` is in `defaultConfig` and flavors do not override it. Which variants use `minSdk 24`?

**Answer:** All of them.

### Exercise 6 — Application ID

**Q:** `demo` suffix `.demo`, `debug` suffix `.debug`. What is the ID of `demoDebug`?

**Answer:** `dev.example.variantlab.demo.debug`.

### Exercise 7 — Namespace

**Q:** Does adding `applicationIdSuffix` change the Java package of `MainActivity`?

**Answer:** No. `namespace`/Java package is a separate layer from the installed application ID.

### Exercise 8 — Resource Precedence

**Q:** `app_name` exists in `main`, `demo`, and `demoDebug`. Which value does `demoDebug` take?

**Answer:** `Demo Debug Lab` from `src/demoDebug`.

### Exercise 9 — Java Source Conflict

**Q:** `src/debug` and `src/main` both define the same fully-qualified Java class. Does the `debug` variant pick the higher-priority class?

**Answer:** No; it risks a duplicate class error. Java sources do not overlay like resources.

### Exercise 10 — Library Variant

**Q:** App `fullRelease` depends on a library with no flavors. Which library variant is chosen?

**Answer:** `release`.

### Exercise 11 — Missing `staging`

**Q:** App has `staging`, library has only `debug`/`release`. Which mechanism do you use?

**Answer:** `matchingFallbacks = ['debug']` on the app's `staging` build type.

### Exercise 12 — Flavor Mismatch

**Q:** App has `demo`, library has `trial`/`full` in the same `tier` dimension. What do you use?

**Answer:** `matchingFallbacks` on the app's `demo` flavor, listing actual library flavors such as `['trial']`.

### Exercise 13 — Missing Dimension

**Q:** Library has dimension `minApi` while the app does not. Which configuration?

**Answer:** `missingDimensionStrategy 'minApi', 'minApi24'` with an actual library flavor.

### Exercise 14 — Build APK

**Q:** Command to build `demoDebug`?

**Answer:** `./gradlew :app:assembleDemoDebug`.

### Exercise 15 — Android App Bundle

**Q:** Can `adb install app-full-release.aab` install it directly?

**Answer:** No; APKs must be generated/distributed via Play/`bundletool`.

### Exercise 16 — JVM vs Android API

**Q:** Does `compileSdk 35` mean Gradle runs on JDK 35?

**Answer:** No. The lab uses JDK 17 to run AGP and Android SDK 35 to compile.

### Exercise 17 — Variant API

**Q:** To disable `demoRelease` before AGP creates the variant, what do you use?

**Answer:** `androidComponents.beforeVariants(selector().withName('demoRelease'))` with `builder.enable = false`.

### Exercise 18 — Tests

**Q:** Are `testDemoDebugUnitTest` and `connectedDemoDebugAndroidTest` the same?

**Answer:** No; one runs locally on the JVM, the other runs Android instrumentation on a device.

### Exercise 19 — `BuildConfig`

**Q:** Why does the lab enable `buildFeatures { buildConfig true }`?

**Answer:** `MainActivity` reads `BuildConfig.FLAVOR`/`BUILD_TYPE`; do not assume `BuildConfig` is auto-generated in every AGP 8.x configuration.

### Exercise 20 — Java CLI Stdout

**Q:** What does `java -cp out VariantMatrix` print?

**Answer:** Four lines in order: `demoDebug`, `demoRelease`, `fullDebug`, `fullRelease`, each followed by a newline.

### Exercise 21 — Hands-On

1. Create the project with the file tree and all code from Section 6.
2. Generate a trusted Wrapper 8.11.1 and install Android SDK 35 / JDK 17.
3. Run `./gradlew --version` and verify JDK/Gradle.
4. Sync Android Studio and observe the two Gradle modules.
5. Confirm four app variants in the Build Variants window.
6. Run `:app:assembleDemoDebug` and `:app:assembleFullRelease`.
7. Run `:core:testDebugUnitTest`; confirm two JUnit tests execute.
8. Compile and run `tools/VariantMatrix.java` with Java 17 and check exact stdout.
9. Install `demoDebug` when a device is available; inspect the three-line UI.
10. Explain the resource overlay of `app_name`/`channel_name`.
11. Add `staging` + `matchingFallbacks` and recount six variants.
12. Enable `beforeVariants` disabling `demoRelease`; verify the missing task, then restore it.
13. Explain `missingDimensionStrategy` assuming the library adds a `minApi` dimension.
14. Plan CI coverage for debug/release/flavors and protection of release signing.

**Success criteria:** successfully build the two-module Java 17 Android app, distinguish the four concepts, understand source-set priority and variant dependencies, and run the Java CLI with expected output.

## 20. Practical Implementation Checklist

- [ ] `settings.gradle` declares the right modules and `pluginManagement` includes `google()`.
- [ ] Root pins the AGP version; Gradle Wrapper is compatible with AGP.
- [ ] JDK running Gradle, Android SDK, and Java compiler target are verified separately.
- [ ] App uses `com.android.application`; library uses `com.android.library`.
- [ ] Each Android module has a `namespace`.
- [ ] App has an `applicationId` and appropriate `versionCode`/`versionName`.
- [ ] `compileSdk`, `minSdk`, and `targetSdk` are properly understood.
- [ ] Every flavor belongs to a valid dimension.
- [ ] Variant combinations are counted before adding dimensions.
- [ ] Source sets are named accurately; no duplicate Java classes in the same variant.
- [ ] Merged resources/manifests are tested for key variants.
- [ ] `BuildConfig` generation is enabled when code needs it.
- [ ] Local library dependencies resolve the right build-type/flavor variants.
- [ ] `matchingFallbacks`/`missingDimensionStrategy` are applied in the right situations.
- [ ] Variant-specific dependencies are properly scoped; debug tooling stays out of release.
- [ ] Custom build logic prefers the public `androidComponents` API.
- [ ] APK/AAB/AAR outputs are read from build metadata rather than hardcoded guessed names.
- [ ] Unit tests and instrumentation tests have distinct coverage.
- [ ] Release signing keys are never committed to the repository.
- [ ] Secrets are never shipped via `BuildConfig`/resources/manifests.
- [ ] CI builds representative variants and verifies release artifacts.
- [ ] Android Studio and CI share the pinned Wrapper/plugin versions.
- [ ] Every major AGP upgrade checks Gradle/JDK/SDK compatibility and migration notes.

## 21. Official References

- [Android Developers — Configure build variants](https://developer.android.com/build/build-variants): module build types/flavors, variant names, source sets, `matchingFallbacks`, `missingDimensionStrategy`.
- [Android Developers — Configure your build](https://developer.android.com/build): Android Gradle DSL, root/module build model.
- [Android Developers — AGP 8.9 release notes](https://developer.android.com/build/releases/agp-8-9-0-release-notes): Gradle 8.11.1, JDK 17, API 35, and AGP 8.9.2 patch.
- [Android Developers — AGP/Gradle compatibility table](https://developer.android.com/build/releases/about-agp): checking versions when upgrading the plugin.
- [Android Developers — Java versions in Android builds](https://developer.android.com/build/jdks): JDK runtime, Android SDK APIs, and desugaring.
- [Android Developers — Write Gradle plugins / Android Components API](https://developer.android.com/build/extend-agp): `finalizeDsl`, `beforeVariants`, `onVariants`.
- [Android Developers — AGP DSL/API migration roadmap](https://developer.android.com/build/releases/gradle-plugin-roadmap): avoiding legacy `applicationVariants`/`variantFilter`.
- [Android Developers — Add app resources](https://developer.android.com/studio/write/add-resources): merge priority and resource conflicts.
- [Android Developers — Manifest merger](https://developer.android.com/build/manage-manifests): merging manifests and `tools` directives.
- [Android Developers — Application module configuration](https://developer.android.com/build/configure-app-module): `applicationId` and `namespace`.
- [Android Developers — Testing](https://developer.android.com/studio/test): JVM unit and instrumentation tests.
- [Android Developers — App signing](https://developer.android.com/studio/publish/app-signing): debug/release signing and protecting keystores.
- [Android Developers — Android App Bundle](https://developer.android.com/guide/app-bundle): APK vs AAB.
- [Gradle — Creating Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): AGP configurations/attributes and variant-aware dependencies.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): `settings.gradle` and project dependencies.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): reproducible Gradle distribution.