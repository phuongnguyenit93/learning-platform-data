# Auditing Removed GTK2 Support and Legacy Time Zone Identifiers

## 1. Two Changes to Check When Upgrading to Java 24

When an application moves from an older JDK to **Java 24**, source code may still compile while **Linux desktop rendering** or **calendar and time zone handling** changes. There are two key compatibility points:

- **JDK-8329471 — Linux Desktop GTK2 Support Is Removed:** JDK 24 **removes the GTK 2 backend** in the `java.desktop` module, mainly affecting **Swing GTK Look and Feel** on Linux. **GTK 3** remains supported. Options `-Djdk.gtk.version=2` or `2.2` **no longer have any effect**.
- **JDK-8340477 — Remove JDK1.1 Compatible Behavior for "EST", "MST", and "HST" Time Zones:** JDK 24 **removes the JDK 1.1-compatible time zone mapping mechanism**; the `sun.timezone.ids.oldmapping` property previously used to enable that mode **no longer works**.

In parallel, **IANA Time Zone Database (TZDB) 2024b** changes values in `ZoneId.SHORT_IDS` for `EST`, `MST`, and `HST` from **fixed offsets** to **region identifiers**. This is a **time zone data** change, distinct from removing the `oldmapping` property.

This lesson belongs to the **Upgrading Applications to Java 24** chapter of module **`JAVA_VERSION_JAVA24`**. Its goal is recognizing clearly what **was removed**, what survives solely for **backward compatibility**, and designing a migration and testing workflow suited to real applications.

### Current Status Through November 2026

| Item | Before Java 24 | Java 24 | Java 25–27 |
| --- | --- | --- | --- |
| **GTK 2** backend in `java.desktop` on Linux | Previously supported when explicitly requested | **Removed** | Do not treat GTK 2 as restorable |
| **GTK 3** backend | Already preferred default | Continues serving Swing GTK LAF | Verify JDK build, desktop environment, and actual GTK library |
| `-Djdk.gtk.version=2/2.2` | Could request GTK 2 | **Ignored** | Remove from launchers |
| `-Dsun.timezone.ids.oldmapping` | Previously enabled JDK 1.1-style mapping | **No longer works** | Do not use as a migration workaround |
| `ZoneId.SHORT_IDS` | Mapping depended on TZDB; previously `EST/MST/HST` had fixed offsets | With **TZDB 2024b+**, maps to IANA regions | May evolve with TZDB updates |
| Three-letter time zone IDs | Retained for compatibility | **Not completely removed**, yet should not be used for new data | Prefer meaningful IANA `ZoneId` or explicit `ZoneOffset` |

**Distinguish states:** "GTK 2 removed" does **not** mean "Swing removed". "Oldmapping removed" does **not** mean every `EST`, `MST`, `HST` string is immediately rejected. Java 24 is an older **non-LTS** release; systems requiring long-term maintenance should run a supported JDK such as **Java 25 LTS**, while still applying the migration guidance below.

## 2. Where Did GTK 2 Disappear?

**GTK** is the graphical toolkit of the Linux desktop. Swing provides a **Look and Feel (LAF)** mechanism to render `JFrame`, `JButton`, menus, dialogs, and widgets matching the host OS style. On Linux, `java.desktop` includes native integration with GTK libraries.

Prior to Java 24, internal JDK code supported both GTK 2 and GTK 3, with GTK 3 already the default. In **JDK 24**, the GTK 2 backend was removed from JDK source and runtime: if an application forces GTK 2 via the old system property, **it still uses GTK 3 whenever GTK integration is selected and available**.

```text
              Java Swing Application
                       |
                   java.desktop
                       |
                   Look and Feel
                 /               \
             Metal            GTK LookAndFeel
                                  |
                     Older JDK: GTK 2 / GTK 3
                     JDK 24+: GTK 3

              GTK 2 backend has been removed
```

This is a **conceptual diagram** and does not claim every Java program on Linux loads GTK 3. **Headless** applications or those using another LAF may not require GTK at all.

### Impact by Application Type

| Application type | Compatibility risk | Required action |
| --- | --- | --- |
| Swing GTK LAF on Linux desktop | UI/theme/fonts, control sizing, focus, file chooser differ from GTK 2 | Test on real GTK 3 with screenshots and UI interaction tests |
| Swing using Metal or third-party LAF | Does not directly rely on JDK's GTK 2 | Test startup, LAF selection, fonts, and rendering |
| Backend Java without GUI | Usually needs no GTK | Run headless where appropriate; do not install GTK for servers |
| Bundled JavaFX | GTK policy depends on **JavaFX version**, cannot be inferred directly from Swing | Read JavaFX docs and test matching runtime |
| App calling **native GTK 2** outside JDK | External native dependency may still require GTK 2 | Inventory custom binaries, plan vendor library upgrades |
| Windows/macOS Swing | JDK-8329471 covers **Linux GTK** specifically | Test OS-native desktop LAFs; do not assume all GUIs changed |

### Two Configurations No Longer Valid in JDK 24

```bash
# Old launch scripts — DO NOT keep to try restoring GTK 2:
java -Djdk.gtk.version=2 -jar desktop-app.jar
java -Djdk.gtk.version=2.2 -jar desktop-app.jar

# Typical valid configuration for JDK 24+ needs no override:
java -jar desktop-app.jar
```

If GTK LAF is desired when available, the application should verify desktop readiness and include a fallback. **Do not use `-Djdk.gtk.version=2` as a rollback option**: the GTK 2 backend code has been deleted.

### Spotting Code Forcing GTK Look and Feel

```java
// Snippet inside a method, not a complete file.
UIManager.setLookAndFeel(
        "com.sun.java.swing.plaf.gtk.GTKLookAndFeel");
```

That class name selects **Swing GTK LookAndFeel**, which does **not mean GTK 2**. If a system-native LAF is wanted, a more resilient approach is trying `UIManager.getSystemLookAndFeelClassName()` and catching initialization failures, falling back to a suitable default LAF when a desktop lacks native GTK.

**Do not confuse `HeadlessException` with a GTK 2 failure.** A container or CI runner without a display cannot open a `JFrame` even if GTK 3 libraries are installed properly.

## 3. Inventorying and Verifying GTK 3 Support on Linux

Before upgrading, locate dependencies:

- `jdk.gtk.version` arguments in startup scripts, Dockerfiles, launchers, service wrappers, and build/CI.
- Legacy GTK 2 packages installed solely to support Swing.
- Code calling `UIManager.setLookAndFeel` or tweaking UI defaults tied to GTK 2 themes.
- Custom JNI/native UI libraries and the exact GTK version **those libraries** use.
- Linux distro, X11/Wayland, Vietnamese fonts/IME, HiDPI scaling, and accessibility.

**Verify the executing JDK:**

```bash
java -version
java -XshowSettings:properties -version
```

Check `java.home`, `java.vendor`, `os.name`, and `os.arch`. When multiple JDKs are installed, `JAVA_HOME` is not guaranteed to match the `java` found on `PATH`.

**System diagnostic tools for GTK 3 (distro-dependent):**

```bash
# When pkg-config and GTK3 development metadata are installed:
pkg-config --modversion gtk+-3.0

# On Linux systems with ldconfig:
ldconfig -p | grep libgtk-3
```

**Lacking `pkg-config` does not prove GTK 3 runtime is missing**, because development tools/headers may simply be absent. Finding `libgtk-3.so` also **does not guarantee Swing renders properly**: a display, fonts, and interactive testing are still required.

**Inspecting the LAF list via Java:**

```java
import java.awt.GraphicsEnvironment;
import javax.swing.UIManager;

System.out.println(GraphicsEnvironment.isHeadless());
System.out.println(UIManager.getSystemLookAndFeelClassName());
for (UIManager.LookAndFeelInfo info :
        UIManager.getInstalledLookAndFeels()) {
    System.out.println(info.getName() + ": " + info.getClassName());
}
```

This is a fragment inside a method. `getInstalledLookAndFeels` lists configured LAFs, **not whether every LAF can initialize on the target machine**. To confirm GTK 3 actually works, launch the GUI on a **Linux desktop with a display** and verify rendering.

## 4. Three-Letter Time Zone IDs: Two Distinct Changes Often Confused

### 4.1. JDK 24 Removes JDK 1.1 Compatibility Mapping

Strings such as **`EST`** (Eastern Standard Time), **`MST`** (Mountain Standard Time), and **`HST`** (Hawaii Standard Time) have a compatibility history in `java.util.TimeZone`.

Before Java 24, a **JDK 1.1-style** mapping mode could be enabled via:

```bash
# LEGACY CONFIG, NO LONGER EFFECTIVE starting in Java 24:
java -Dsun.timezone.ids.oldmapping=true -jar app.jar
```

JDK-8340477 **removed this behavior**. Thus the flag no longer restores old time zone interpretations. Migrate **configs and stored data** to meaningful identifiers instead of keeping a dead property.

**Do not conclude "Java 24 removed EST/MST/HST from all APIs".** The three-letter names still appear in compatibility paths of `TimeZone` and `ZoneId.SHORT_IDS`; the issue is that they are **ambiguous or mapping-dependent**, unsuitable for new scheduling data.

### 4.2. TZDB 2024b Changes `ZoneId.SHORT_IDS`

| Legacy ID | Common old value | `ZoneId.SHORT_IDS` with TZDB 2024b+ | Current typical offset |
| --- | --- | --- | --- |
| `EST` | Fixed offset **`-05:00`** | **`America/Panama`** | UTC−05:00 |
| `MST` | Fixed offset **`-07:00`** | **`America/Phoenix`** | UTC−07:00 |
| `HST` | Fixed offset **`-10:00`** | **`Pacific/Honolulu`** | UTC−10:00 |

Per Oracle **JDK-8340138** and `ZoneId.SHORT_IDS` Javadoc, these regions **observe no DST in modern times**. **Do not treat a region and a fixed offset as identical across all historical dates**: IANA regions carry historical rules and data that can be updated.

**Crucial distinction:** This is a **TZDB 2024b data update** and can be backported to older JDKs via update releases; **not every Java 23 host necessarily keeps the old mapping**. When comparing environments, record **JDK vendor/build and TZDB version**, not just the major version number.

Oracle also notes that **parsing of textual zone abbreviations `EST/MST/HST` did not change merely because `SHORT_IDS` mappings updated**. Do not conflate **text abbreviation parsing**, **`ZoneId.of(alias, SHORT_IDS)`**, and **`TimeZone.getTimeZone(alias)`**: they are separate code paths. If an app uses `DateTimeFormatter` with localized zone names, test that exact formatter, locale, and real input data.

### Why Shouldn't `EST` Mechanically Become `America/Panama`?

`EST` is sometimes used to mean **fixed UTC−05:00**, and other times the author truly meant **New York local time**. Those two meanings diverge in summer:

| ID | 2025-01-15 | 2025-07-15 |
| --- | --- | --- |
| `America/New_York` | **UTC−05:00** | **UTC−04:00** due to DST |
| `America/Panama` | **UTC−05:00** | **UTC−05:00** |
| `ZoneOffset.of("-05:00")` | **UTC−05:00** | **UTC−05:00** |
| `America/Denver` | **UTC−07:00** | **UTC−06:00** due to DST |
| `America/Phoenix` | **UTC−07:00** | **UTC−07:00** |

**A time zone is a set of time-varying rules, not just today's offset.** Determine the **actual location and business rules** before replacing aliases.

### Other Abbreviations Are Also Ambiguous

`CST` can mean North American **Central Standard Time** or **China Standard Time**. Even though `ZoneId.SHORT_IDS` maps `CST → America/Chicago`, a customer in China needs **`Asia/Shanghai`**. Likewise, abbreviations should not be used to infer a user's geographic location.

**Recommended rules:**

- Schedules tied to **New York**: use `ZoneId.of("America/New_York")`.
- Schedules tied to **Hanoi/Ho Chi Minh City**: use `ZoneId.of("Asia/Ho_Chi_Minh")`.
- Schedules in **Honolulu**: use `ZoneId.of("Pacific/Honolulu")`.
- When a contract **requires only a fixed offset**: use `ZoneOffset.of("-05:00")`, without calling it New York time.
- Absolute timestamps: prefer `Instant` or standard UTC representations per protocol.

## 5. `TimeZone` and `ZoneId` Behave Differently on Invalid IDs

`java.util.TimeZone` remains for compatibility. If passed an ID the JDK **does not recognize**, `TimeZone.getTimeZone(String)` can **silently return GMT** without throwing. That is why it should never serve as a **time zone validator**.

```java
import java.time.DateTimeException;
import java.time.ZoneId;
import java.util.TimeZone;

System.out.println(TimeZone.getTimeZone("No/Such_Zone").getID());
// GMT — fallback many applications fail to notice.

try {
    ZoneId.of("No/Such_Zone");
} catch (DateTimeException expected) {
    System.out.println("Invalid ZoneId rejected");
}
```

The snippet belongs inside a method. `ZoneId.of` **rejects invalid/unknown zone names**, letting API boundaries fail fast.

When **reading surviving three-letter data** during a transition period:

```java
String oldId = "EST";
System.out.println(ZoneId.SHORT_IDS.get(oldId));
// America/Panama on JDKs with TZDB 2024b+

ZoneId compatible = ZoneId.of(oldId, ZoneId.SHORT_IDS);
System.out.println(compatible); // America/Panama
```

**This is only a compatibility path, not a new data-standardization rule.** Do not pass `SHORT_IDS` into validators for protocols that allow only IANA region IDs. Choose the right `ZoneId` for the business domain, log mapping decisions, and test historical data.

## 6. DST Gaps and Overlaps: Essential Pre-Migration Tests

In regions observing DST, a `LocalDateTime` does not always map uniquely to one `Instant`:

- **Gap:** `2025-03-09 02:30` in `America/New_York` **does not exist**; clocks jump from 02:00 to 03:00.
- **Overlap:** `2025-11-02 01:30` in `America/New_York` **occurs twice** when clocks fall back one hour.

`java.time.zone.ZoneRules.getValidOffsets(LocalDateTime)` checks this:

| Offset count | Meaning | What the app should do |
| --- | --- | --- |
| **0** | Local time falls in a **gap**, no valid instant | Reject or apply a pre-defined gap policy |
| **1** | Valid, unambiguous local time | Convert to `ZonedDateTime` using the valid offset |
| **2** | Local time falls in an **overlap**, either offset is possible | Select offset per business policy or ask user to confirm |

**Do not treat `LocalDateTime.atZone(zone)` as a sole validation step**: it applies default gap/overlap resolution rules that may silently shift user-entered times. For critical scheduling, validate beforehand with `ZoneRules` and persist **`Instant` + `ZoneId` or offset** per business rules.

## 7. Complete Java Program: Auditing GTK and Time Zones

Create file **`GtkTimezoneMigrationAudit.java`**. The program:

1. Prints JDK, OS, **headless** status, system LAF, and discoverable LAFs.
2. Prints `EST/MST/HST` mappings directly from runtime `ZoneId.SHORT_IDS`.
3. Compares winter/summer offsets in New York/Panama and Denver/Phoenix.
4. Demonstrates `TimeZone.getTimeZone` falling back to GMT on invalid IDs while `ZoneId.of` rejects them.
5. Checks New York **DST gap/overlap**.
6. Only when given `show-gui` and a display is available, opens a Swing window for UI inspection without forcing GTK 2.

```java
import java.awt.GraphicsEnvironment;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneRules;
import java.util.List;
import java.util.TimeZone;
import javax.swing.JButton;
import javax.swing.JFrame;
import javax.swing.SwingUtilities;
import javax.swing.UIManager;
import javax.swing.WindowConstants;

public class GtkTimezoneMigrationAudit {
    private static final Instant WINTER =
            Instant.parse("2025-01-15T12:00:00Z");
    private static final Instant SUMMER =
            Instant.parse("2025-07-15T12:00:00Z");

    private static void printZone(String name) {
        ZoneId zone = ZoneId.of(name);
        System.out.printf("%-23s winter=%s summer=%s%n",
                name,
                zone.getRules().getOffset(WINTER),
                zone.getRules().getOffset(SUMMER));
    }

    private static void auditZones() {
        System.out.println("SHORT_IDS from runtime:");
        for (String id : List.of("EST", "MST", "HST")) {
            String mapped = ZoneId.SHORT_IDS.get(id);
            System.out.println(id + " -> " + mapped);
            if (mapped != null) {
                ZoneId alias = ZoneId.of(id, ZoneId.SHORT_IDS);
                System.out.println("  resolved: " + alias.getId());
            }
        }

        printZone("America/New_York");
        printZone("America/Panama");
        printZone("America/Denver");
        printZone("America/Phoenix");
        printZone("Pacific/Honolulu");
        printZone("Asia/Ho_Chi_Minh");
        System.out.println("Fixed UTC-05:00: "
                + ZoneOffset.of("-05:00").getId());

        System.out.println("Unknown TimeZone fallback: "
                + TimeZone.getTimeZone("No/Such_Zone").getID());
        try {
            ZoneId.of("No/Such_Zone");
            throw new AssertionError("Expected invalid zone ID");
        } catch (DateTimeException expected) {
            System.out.println("Unknown ZoneId: rejected");
        }

        ZoneRules nyRules = ZoneId.of("America/New_York").getRules();
        LocalDateTime gap = LocalDateTime.of(2025, 3, 9, 2, 30);
        LocalDateTime overlap = LocalDateTime.of(2025, 11, 2, 1, 30);
        System.out.println("NY gap valid offsets: "
                + nyRules.getValidOffsets(gap).size());
        System.out.println("NY overlap valid offsets: "
                + nyRules.getValidOffsets(overlap).size());
    }

    private static void auditGui(boolean showGui) {
        boolean headless = GraphicsEnvironment.isHeadless();
        System.out.println("Headless: " + headless);
        System.out.println("Requested jdk.gtk.version: "
                + System.getProperty("jdk.gtk.version", "<unset>"));
        System.out.println("System LAF: "
                + UIManager.getSystemLookAndFeelClassName());

        for (UIManager.LookAndFeelInfo info :
                UIManager.getInstalledLookAndFeels()) {
            System.out.println("Installed LAF: "
                    + info.getName() + " / " + info.getClassName());
        }

        if (!showGui || headless) {
            System.out.println("GUI not requested/available");
            return;
        }

        SwingUtilities.invokeLater(() -> {
            try {
                UIManager.setLookAndFeel(
                        UIManager.getSystemLookAndFeelClassName());
            } catch (Exception e) {
                System.err.println("System LAF unavailable: "
                        + e.getClass().getSimpleName());
                // Keep default LookAndFeel instead of forcing GTK 2.
            }

            JFrame frame = new JFrame("JDK desktop migration smoke test");
            frame.setDefaultCloseOperation(
                    WindowConstants.DISPOSE_ON_CLOSE);
            frame.add(new JButton("Check font / theme / focus"));
            frame.setSize(460, 140);
            frame.setLocationRelativeTo(null);
            frame.setVisible(true);
        });
    }

    public static void main(String[] args) {
        System.out.println("JDK: " + Runtime.version());
        System.out.println("OS: " + System.getProperty("os.name"));
        auditZones();
        auditGui(args.length > 0 && "show-gui".equals(args[0]));
    }
}
```

### Compile and Run on JDK 24

```bash
java -version
javac -version
javac --release 24 GtkTimezoneMigrationAudit.java

# Inspect data and LAF metadata without requiring a display:
java -Djava.awt.headless=true GtkTimezoneMigrationAudit
```

**No `--enable-preview` or `--add-modules` needed**: the program uses standard `java.time`, AWT, and Swing. To verify **real GTK 3** on a **Linux desktop with a display**, run:

```bash
java GtkTimezoneMigrationAudit show-gui
```

In PowerShell, run each command on its own line. On Windows/macOS, the time zone audit remains useful, while the GUI opens with **that OS's own** LAF rather than proving Linux GTK 3.

### Representative Output Expected on JDK 24 / TZDB 2024b+

```text
EST -> America/Panama
MST -> America/Phoenix
HST -> Pacific/Honolulu
America/New_York        winter=-05:00 summer=-04:00
America/Panama          winter=-05:00 summer=-05:00
America/Denver          winter=-07:00 summer=-06:00
America/Phoenix         winter=-07:00 summer=-07:00
Unknown TimeZone fallback: GMT
Unknown ZoneId: rejected
NY gap valid offsets: 0
NY overlap valid offsets: 2
```

**These are expectations based on 2025 DST rules and data, not logs captured from a live host.** JDK vendor/build, TZDB, `Headless`, and LAF lists may vary. Lines for `Pacific/Honolulu` and `Asia/Ho_Chi_Minh` are also printed and need not match the exact ordering shown in the excerpt.

**Especially important:** `getInstalledLookAndFeels()` **does not prove** the GTK 3 backend loaded cleanly; actually open the GUI on a Linux desktop and inspect rendering, focus/IME, accessibility, and native stderr errors.

## 8. Moving from Legacy Aliases to Intent-Driven Time Data

### 8.1. Distinct Definitions of `Instant` and `LocalDateTime`

`Instant` is **an absolute point** on the UTC timeline; `LocalDateTime` is a local date-time **without zone or offset**; `ZonedDateTime` combines date-time with a zone and its rules.

This snippet uses a **geographic region** for a New York schedule:

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;

Instant storedUtc = Instant.parse("2025-07-15T12:00:00Z");
ZoneId userZone = ZoneId.of("America/New_York");
ZonedDateTime local = storedUtc.atZone(userZone);
System.out.println(local.getOffset()); // -04:00
```

This is a method fragment. **Never** store only `"EST"` or `"-05:00"` for a recurring daily 09:00 New York meeting: in summer, the offset shifts to `-04:00`.

**Storage principles:**

- Past events: store `Instant`/UTC plus zone metadata if needed for contextual display.
- Recurring **local-time** schedules: store **`LocalDateTime/LocalTime` alongside an IANA `ZoneId`**, recurrence rules, and gap/overlap policies.
- Offset-only contracts: use `ZoneOffset` or `OffsetDateTime` without masquerading as a city.
- Cross-service communication: standardize timezone IDs rather than relying on per-process `user.timezone` defaults.

**Crucially for historical data migration:** if a record already stored an accurate `Instant`, **do not recalculate or shift that instant** just because a timezone alias changed. Update only **region metadata and local-time interpretation logic** per business review, keeping raw data/audit trails for reconciliation.

### 8.2. Business-Intent Mapping Decision Table

| Legacy data | What must be verified | Potential correct new value |
| --- | --- | --- |
| `EST` for New York schedules | Does it follow New York DST? | `America/New_York` |
| `EST` for fixed UTC−05:00 contracts | Is it truly season-independent? | `ZoneOffset.of("-05:00")` |
| `MST` for Denver | Does it follow Denver DST? | `America/Denver` |
| `MST` for Phoenix | Is Phoenix the real location? | `America/Phoenix` |
| `HST` for Honolulu | Actually a Hawaii schedule? | `Pacific/Honolulu` |
| `CST` for Chinese customers | Intended as China Standard Time? | `Asia/Shanghai` |
| `VST` for Vietnam | Vietnam local schedule? | `Asia/Ho_Chi_Minh` |
| Empty ID, typo, or unknown origin | Any trustworthy location/audit data? | **Flag for triage**, do not default silently to GMT |

**Do not replace `"EST"` with `"America/Panama"` across every database table** solely because `SHORT_IDS` maps it that way. A legacy alias might sit inside **free text, product codes, or non-timezone fields**, and even when it is a time zone it can carry multiple meanings.

### 8.3. Removing Obsolete Configurations

In Java 24+, purge both legacy configuration families:

```bash
# Do not keep these flags:
# -Djdk.gtk.version=2
# -Djdk.gtk.version=2.2
# -Dsun.timezone.ids.oldmapping=true

# Example default timezone config when an app genuinely needs one:
java -Duser.timezone=Asia/Ho_Chi_Minh -jar app.jar
```

`-Duser.timezone=Asia/Ho_Chi_Minh` is a **process-level** default, not a substitute for per-customer `ZoneId`. Multi-region applications should pass explicit time zones per request/record.

## 9. Controlled Upgrade Procedure

### Step 1 — Inventory

Record **JDK vendor/build**, OS, desktop environment, launch scripts, and native dependencies. Search for `jdk.gtk.version=2`/`2.2` and `sun.timezone.ids.oldmapping`. Audit fields that **actually represent time zones**: `user.timezone`, `ZoneId.SHORT_IDS`, `TimeZone.getTimeZone`, `Calendar`, `SimpleDateFormat`, `DateTimeFormatter`, DB columns, and JSON API payloads.

### Step 2 — Identify the Time Zone Source of Truth

For schedules, ask what **location/business context** applies, whether DST applies, and whether historical timestamps are UTC or local. Flag cases **that cannot be inferred unambiguously** from EST/MST/HST and schedule confirmation or manual cleanup with an audit trail.

### Step 3 — Update Code and Normalize Schemas

Move business logic to **`java.time`**. Validate with `ZoneId.of(regionId)`; restrict `ZoneId.of(alias, SHORT_IDS)` to controlled **legacy data-reading migration steps**, never as a default policy. Version converted data and retain original zone/offset hints where needed for rollback.

### Step 4 — Test Swing on Linux Desktop

Run on real **distro, GTK 3, display server, fonts, and DPI**. Inspect dialogs, menus, popups, focus order, input methods (especially Vietnamese Unicode), file choosers, accessibility, and LAF fallbacks. Do not use a headless container as proof that production UI renders properly.

### Step 5 — Test Dates/Times, TZDB, and Locales

Test **winter/summer**, **DST gaps/overlaps**, historical dates, invalid IDs, and ambiguous aliases. JDK 24 also updates **CLDR 46**; localized zone display names and formatting may shift even though `Instant` stays unchanged. Do not compare localized zone display names as if they were IANA IDs.

### Step 6 — Canary Rollout and Rollback

Monitor GUI crashes, LAF init errors, `DateTimeException`, appointment shifts, lingering aliases, and drift across services on differing JDK/TZDB versions. On regression, **do not reverse schemas blindly**: recover using audit logs/source records and apply policy fixes cleanly.

## 10. Test Matrix from Older JDKs to Java 24+

| Test case | Environment | Expected outcome |
| --- | --- | --- |
| Swing GTK 3 GUI | JDK 24+ / real Linux desktop | UI works; no JDK GTK 2 needed |
| `-Djdk.gtk.version=2` | JDK 24+ / Swing GTK LAF | Flag no longer causes JVM to pick GTK 2 |
| Headless GUI audit | `-Djava.awt.headless=true` | Skips `JFrame`; timezone audit still passes |
| `-Dsun.timezone.ids.oldmapping=true` | JDK 24+ | Property **has no effect** |
| `ZoneId.SHORT_IDS.get("EST")` | JDK with TZDB 2024b+ | `America/Panama` |
| `ZoneId.SHORT_IDS.get("MST")` | JDK with TZDB 2024b+ | `America/Phoenix` |
| `ZoneId.SHORT_IDS.get("HST")` | JDK with TZDB 2024b+ | `Pacific/Honolulu` |
| New York summer | `2025-07-15` / current TZDB | `-04:00`; Panama `-05:00` |
| Denver summer | `2025-07-15` / current TZDB | `-06:00`; Phoenix `-07:00` |
| New York gap | `2025-03-09 02:30` | `getValidOffsets` returns **0** |
| New York overlap | `2025-11-02 01:30` | `getValidOffsets` returns **2** |
| Invalid ID | `TimeZone.getTimeZone` vs `ZoneId.of` | Legacy falls back to **GMT**; modern throws `DateTimeException` |
| Multi-JVM TZDB mix | Staging/production | Mapping, serialization, and scheduling obey tested contracts |

**These cases must run on your product's actual JVM/distro/TZDB**, not be treated as pre-measured benchmark figures. If an older JDK update already backported TZDB 2024b, it may exhibit the new mappings before Java 24.

## 11. Common Migration Pitfalls

| Symptom/misconception | Cause | How to fix |
| --- | --- | --- |
| "Java 24 deleted Swing." | Only the JDK's **GTK 2 backend** was removed | Swing still works; test GTK 3 or appropriate LAF |
| `jdk.gtk.version=2` set yet UI looks different | Flag **ignored** in JDK 24+ | Remove flag, test GTK 3 theme/font/layout |
| Swing fails to open in container | Missing display / headless, not necessarily GTK failure | Check `GraphicsEnvironment.isHeadless()` |
| GTK LAF fails to load | Missing GTK 3/native dependencies or desktop env | Fallback LAF, check OS and native load logs |
| Java server still runs without GTK installed | Does not use Swing GTK LAF | Do not install GTK merely because `java.desktop` exists |
| "EST/MST/HST completely deleted." | **Oldmapping** removed, not every alias | Normalize to IANA regions; know legacy APIs remain |
| `sun.timezone.ids.oldmapping=true` didn't fix bug | Property is **disabled** | Fix data/timezone IDs rather than adding JVM flags |
| New York summer schedule wrong when using EST | Resolved to `America/Panama` or `-05:00` instead of New York | Use `America/New_York` for New York schedules |
| Denver schedule wrong when using MST | Picked non-DST Phoenix instead of Denver | Use `America/Denver` per business rules |
| `TimeZone.getTimeZone("Typo/Zone")` didn't throw | Legacy API defaults to GMT | Validate with `ZoneId.of`, log invalid IDs |
| Local-time event jumps/duplicates at DST | Regional **gap** or **overlap** | Validate `ZoneRules.getValidOffsets` before converting |
| Displayed zone names shift across JDKs | TZDB/CLDR updated labels | Compare offsets/IDs/semantics, test locales |
| `-Duser.timezone=EST` applied to all users | Process default does not fit multi-zone customers | Store `ZoneId` per user/record |
| Services interpret aliases differently | Different JDK/TZDB versions or inconsistent defaults | Standardize wire contracts, migrate cleanly by version |

## 12. Practice Exercises

1. **GTK:** Does JDK 24 running `-Djdk.gtk.version=2` on Linux still load JDK's GTK 2? **No**; the flag has no effect, and only GTK 3 remains in the JDK backend.
2. **Scope:** Does a headless Java HTTP service need GTK 3 because Java 24 removed GTK 2? **No**, if it renders no GUI.
3. **Legacy timezones:** Does `-Dsun.timezone.ids.oldmapping=true` still restore JDK 1.1 handling of `EST`? **No**.
4. **Three mappings:** Where does TZDB 2024b+ map `EST/MST/HST`? **`America/Panama`, `America/Phoenix`, `Pacific/Honolulu`**.
5. **Scheduling:** For 09:00 daily in New York, use `America/Panama` or `America/New_York`? **`America/New_York`** because DST applies.
6. **Correctness:** Does a `LocalDateTime` always map to exactly one `Instant`? **No**, during DST gaps/overlaps.
7. **Parsing:** Does `TimeZone.getTimeZone` always throw on a non-existent ID? **No**; it can return GMT.
8. **Consistency:** Can two services with identical source yet different TZDBs render/offset historical schedules differently? **Yes**; data control and testing are required.
9. **Rollback:** Should `SHORT_IDS` be used to bulk-replace `EST` with `America/Panama`? **No**; each schedule type and location meaning must be verified.

### Deployment Checklist

- [ ] Verified actual runtime's JDK vendor/build, OS, desktop/headless state, and TZDB version.
- [ ] Removed `-Djdk.gtk.version=2/2.2` from Java 24+ startup.
- [ ] Tested Swing GTK 3 on a real Linux desktop if the app has a UI.
- [ ] Did not attempt to re-insert GTK 2 into the JDK or force LAF classes to bypass removal.
- [ ] Stripped `sun.timezone.ids.oldmapping` from launch scripts and config templates.
- [ ] Inventoried timezone aliases **by exact data field** and verified business meaning.
- [ ] Adopted **IANA `ZoneId`** for geographic zones and **`ZoneOffset`** for fixed offsets.
- [ ] Adopted **`Instant`** for absolute timestamps and stored zones for recurring local schedules.
- [ ] Tested winter/summer, **gaps/overlaps**, historical timestamps, and invalid IDs.
- [ ] Did not treat `TimeZone.getTimeZone` GMT fallback as successful validation.
- [ ] Checked CLDR/locales and interop between services running different JDK/TZDB versions.
- [ ] Maintained audit logs, rollback policies, and a JDK still receiving security updates.

## Official and Applicable Documentation

1. [Oracle — Consolidated JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): **JDK-8329471** removing `java.desktop` GTK 2, **JDK-8340477** removing `sun.timezone.ids.oldmapping`, **JDK-8340138** on TZDB 2024b and `ZoneId.SHORT_IDS`.
2. [Oracle — JDK 24 Migration Guide: Removed Tools and Components](https://docs.oracle.com/en/java/javase/24/migrate/removed-tools-and-components.html): lists both GTK 2 and JDK 1.1-style timezone changes in Java 24.
3. [Oracle — JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html): JDK 24 removals remain relevant when moving to newer releases.
4. [Oracle — Java SE 24 `ZoneId`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/ZoneId.html): `ZoneId.SHORT_IDS` and parsing/validating IANA region IDs.
5. [Oracle — Java SE 24 `TimeZone`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/TimeZone.html): legacy three-letter aliases, `TimeZone.getTimeZone` GMT fallback on invalid IDs.
6. [Oracle — Java SE 24 `ZoneRules`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/zone/ZoneRules.html): `getValidOffsets` to distinguish DST gaps/overlaps.
7. [Oracle — Java SE 24 `UIManager`](https://docs.oracle.com/en/java/javase/24/docs/api/java.desktop/javax/swing/UIManager.html): managing/inspecting Swing Look and Feel.
8. [Oracle — Java SE 24 `GraphicsEnvironment`](https://docs.oracle.com/en/java/javase/24/docs/api/java.desktop/java/awt/GraphicsEnvironment.html): `isHeadless()` and GUI creation preconditions.
9. [Oracle — Java SE 24 `Instant`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/Instant.html) and [`ZonedDateTime`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/time/ZonedDateTime.html): absolute timestamps and region-based local date-times.
10. [IANA — Time Zone Database](https://www.iana.org/time-zones): source of timezone rules that may change across updates.
