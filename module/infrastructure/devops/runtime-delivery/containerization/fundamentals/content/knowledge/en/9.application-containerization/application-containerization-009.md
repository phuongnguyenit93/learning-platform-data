# Configuring Locale, Timezone, and Encoding According to Application Requirements

## 1. Objectives and Scope

Applications running inside containers must still process text, dates, times, and data according to deterministic rules. A process can start successfully yet display Vietnamese diacritics incorrectly, sort strings improperly, write logs with skewed timezones, or read files with an unexpected encoding if the runtime environment lacks proper configuration.

Three concepts frequently conflated are **locale**, **timezone**, and **encoding**. They are related, yet solve different problems:

- **Locale** governs language- and region-specific rules such as date, number, and currency formatting, collation order, and certain character classification behaviors.
- **Timezone** governs how an absolute point in time is converted into local time, including UTC offsets and historical rule changes.
- **Encoding** governs how characters are represented as bytes, such as UTF-8.

Configuring these values requires considering the base image, system libraries, and the application runtime. Setting environment variables alone does not guarantee that a locale is installed, a timezone database is present, or legacy data has been converted to UTF-8.

This lesson belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, focusing on how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Preparing locale, timezone, and encoding is part of application configuration so images behave consistently across development machines, CI, and deployment environments.

After this lesson, learners will be able to:

- Distinguish locale, timezone, and encoding.
- Choose suitable defaults for containerized applications.
- Install and configure locales and tzdata on Debian, Alpine, and minimal images.
- Set environment variables for Docker, Compose, and Kubernetes.
- Recognize differences between OS behavior and Java, Node.js, Python, .NET, or Go runtimes.
- Verify character, formatting, and time bugs inside the final runtime image itself.

## 2. Distinguishing Locale, Timezone, and Encoding

### 2.1. Locale Defines Language and Regional Rules

Locale can affect many program behaviors:

| Locale Component | Impact |
|---|---|
| LC_CTYPE | Character classification, character handling, and encoding conventions within the locale environment |
| LC_TIME | Date, month, weekday name, and time formatting |
| LC_NUMERIC | Decimal separator and digit grouping separator |
| LC_MONETARY | Monetary formatting and currency symbols |
| LC_COLLATE | String comparison and sorting rules |
| LC_MESSAGES | Message language for certain programs |
| LANG | Default locale for categories not explicitly set |
| LC_ALL | Overrides all locale categories |

For instance, the same numeric value may be formatted with different decimal separators across locales. December 1 can also be rendered in day/month/year or month/day/year order. These rules are useful in user-facing interfaces and reports.

For machine-readable data, use unambiguous formats such as ISO 8601, protocol-specified dot decimals, or schema-defined formats. Never let business data processing outcomes implicitly depend on the host machine's locale.

### 2.2. Timezone Defines Local Time Rules

A timezone maps a UTC instant to local time. A timezone can have both a UTC offset and rules that change over time. These rules are stored in a timezone database, commonly called tzdata or zoneinfo.

Examples:

- Etc/UTC represents Coordinated Universal Time (UTC).
- Asia/Ho_Chi_Minh is the IANA timezone name for Vietnam time.
- America/New_York has daylight saving time rules that change across history and local regulations.

Timezone does not change the kernel system clock. Containers normally share the host clock; the TZ variable or /etc/localtime file only affects how libraries and applications interpret or display local time.

Avoid replacing a timezone with a fixed offset such as UTC+7 when the application must handle regional rules over time. IANA names allow libraries to look up historical rules and updates shipped in tzdata.

### 2.3. Encoding Defines How Characters Become Bytes

Encoding specifies how characters are represented in data. UTF-8 is the standard choice for web applications and distributed systems because it maintains ASCII compatibility, supports Unicode, and is used across modern protocols.

A Vietnamese accented character may be represented by multiple UTF-8 bytes. If a program reads UTF-8 bytes as a different encoding, the result is typically garbled characters (mojibake). Setting LANG does not automatically convert bytes of existing files; conversion must be performed explicitly using tools or application logic.

Distinguish among:

- Encoding of source files, configs, CSVs, logs, or input data.
- Default encoding used by the runtime when reading/writing.
- Encoding declared in protocols, such as HTTP Content-Type.
- Database encoding and collation.
- Locale used by the application for formatting or sorting.

These layers must align with the data contract. For example, an API may exchange UTF-8 JSON while a user interface formats dates and numbers using the vi-VN locale.

## 3. Choosing Defaults for Containerized Applications

### 3.1. Use UTC for Services and Logs

For backend services, workers, and background jobs, UTC is usually the easiest operational default:

- Logs from multiple nodes can be correlated along a single timeline.
- Stored timestamps do not depend on container or host timezones.
- Avoids confusion when deploying across multiple regions.
- Eliminates daylight saving time edge cases when storing absolute timestamps.

You can set:

~~~dockerfile
ENV TZ=Etc/UTC
~~~

Applications should store timestamps in UTC or types representing absolute instants. When displaying to users, convert to the appropriate timezone in the presentation or business layer.

If business logic requires schedules in local time, such as working hours in Vietnam, store the IANA timezone alongside the required schedule rules or data. An instant in time and a wall-clock local time are not the same data type: local time can be ambiguous when timezone offsets shift.

### 3.2. Choose Regional Locales Only for User-Facing Needs

Not every backend needs the vi-VN locale. Needs can be categorized into:

- **Machine-data services:** prefer invariant formats, typically UTC and UTF-8; use Locale.ROOT or protocol rules for technical operations.
- **Vietnamese content-generating services:** may need the vi-VN locale for date, number, or message formatting.
- **Multilingual services:** read the locale from the request or user profile and format at the application layer; avoid mutating process-wide global locale per request if libraries use global state.
- **File-processing workers:** determine input encoding from the file contract rather than guessing from the container's locale.

### 3.3. Configure Consistent Encoding

For new systems, standardize on UTF-8 across data boundaries:

- Source code and configuration files are saved in UTF-8.
- JSON and HTTP payloads use UTF-8 per protocol standards.
- Databases, connections, and drivers are configured for Unicode support.
- CSV or exchange files specify encoding and BOM conventions if any.
- Logs are written in UTF-8 and collected in a consistent format.

LANG or LC_CTYPE variables can affect programs relying on OS locale, but they do not replace encoding declarations at the API, database, or file-format layers.

## 4. Common Locale Environment Variables

### 4.1. LANG

LANG sets the default locale. Example:

~~~dockerfile
ENV LANG=C.UTF-8
~~~

C.UTF-8 is commonly used when a UTF-8 environment is needed without requiring full regional rules of a specific language locale. Availability and implementation depend on the base image/libc, so verify on the image being used.

If the application needs Vietnamese regional formatting, a specific locale such as vi_VN.UTF-8 can be used on systems where that locale is installed and generated.

### 4.2. LC_ALL

LC_ALL overrides all locale categories. Example:

~~~dockerfile
ENV LC_ALL=C.UTF-8
~~~

When LC_ALL is set, individual LC_TIME, LC_NUMERIC, or LC_COLLATE settings no longer take precedence. Therefore, do not set LC_ALL mechanically if the application requires distinct categories. A more flexible configuration sets LANG as the default and overrides only the specific categories actually needed.

### 4.3. LC_CTYPE and LANGUAGE

LC_CTYPE relates to character classification and locale-based encoding. LANGUAGE is an extension variable often used by GNU gettext to select message languages; it does not replace LANG and does not control all date/number formatting.

Configuration example:

~~~dockerfile
ENV LANG=vi_VN.UTF-8
ENV LC_CTYPE=vi_VN.UTF-8
ENV LC_TIME=vi_VN.UTF-8
ENV LC_NUMERIC=vi_VN.UTF-8
ENV LANGUAGE=vi:en
~~~

These values only take the intended effect if the vi_VN.UTF-8 locale exists in the system and the application uses the corresponding categories. If the locale is not installed, some glibc programs may emit warnings or fall back to another locale.

## 5. Installing Locales and Timezones on Debian/Ubuntu

### 5.1. Installing Vietnamese Locale and tzdata

Debian/Ubuntu images use glibc. To generate the vi_VN.UTF-8 locale, install the locales package and enable that locale. Also install tzdata if the application requires the OS timezone database.

~~~dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
       locales \
       tzdata \
       ca-certificates \
    && sed -i '/^# vi_VN.UTF-8 UTF-8/s/^# //' /etc/locale.gen \
    && locale-gen vi_VN.UTF-8 \
    && rm -rf /var/lib/apt/lists/*

ENV LANG=vi_VN.UTF-8
ENV TZ=Asia/Ho_Chi_Minh

WORKDIR /app
COPY app /app/app
ENTRYPOINT ["/app/app"]
~~~

The locale-gen command compiles locale data from `/etc/locale.gen`. If Vietnamese regional formatting is unnecessary and only UTF-8 is needed, C.UTF-8 can be chosen if provided by the base image and verified via `locale -a`.

DEBIAN_FRONTEND=noninteractive is set for the package installation command to avoid interactive prompts during build. There is no need to persist this variable as a permanent ENV in the runtime image.

### 5.2. Setting Timezone Files

The TZ variable is usually sufficient for many runtimes and libraries, but some programs read /etc/localtime or require zoneinfo files. When explicitly setting the OS timezone, you can create a symlink:

~~~dockerfile
RUN ln -snf /usr/share/zoneinfo/Asia/Ho_Chi_Minh /etc/localtime \
    && echo "Asia/Ho_Chi_Minh" > /etc/timezone
~~~

This command must run after tzdata has been installed. /etc/timezone is mainly metadata used by certain tools; /etc/localtime is the file or symlink read by many libc implementations to determine the default timezone.

Avoid changing the timezone inside a running container by manually editing system files when you can build a new image with explicit configuration. Configuration is far easier to test and reproduce when declared in a Dockerfile or deployment manifest.

## 6. Configuring on Alpine and musl

Alpine uses musl libc and BusyBox, so its locale model differs from glibc. You cannot assume Debian's locale-gen instructions or locale archives apply intact on Alpine.

musl supports UTF-8 in its locale model, but regional locale rules such as collation, date/number formatting, and locale data are not fully equivalent to all glibc locales. If an application requires complex regional/language processing, verify the application libraries and supplemental packages available for that exact Alpine version.

Example installing tzdata on Alpine:

~~~dockerfile
FROM alpine:3.21

RUN apk add --no-cache tzdata ca-certificates

ENV TZ=Asia/Ho_Chi_Minh

RUN cp /usr/share/zoneinfo/Asia/Ho_Chi_Minh /etc/localtime \
    && echo "Asia/Ho_Chi_Minh" > /etc/timezone

WORKDIR /app
COPY app /app/app
ENTRYPOINT ["/app/app"]
~~~

With Alpine, test the actual locale observed by the application rather than inferring from LANG being set. If the requirement is simply UTF-8, verify with a real program reading/writing Vietnamese characters. If complex regional formatting is needed, consider a glibc base image or application-layer locale/ICU libraries.

## 7. Distroless and Scratch

### 7.1. Distroless

Distroless images usually lack a shell or package manager. Consequently, you cannot enter the container and run apt/apk to install locales or tzdata. Choose the right runtime variant and verify included components, or copy required data from a build stage.

General example using multi-stage builds to copy timezone data:

~~~dockerfile
FROM debian:bookworm-slim AS assets
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

FROM gcr.io/distroless/base-debian12:nonroot AS runtime
ENV TZ=Asia/Ho_Chi_Minh
COPY --from=assets /usr/share/zoneinfo/Asia/Ho_Chi_Minh /usr/share/zoneinfo/Asia/Ho_Chi_Minh
COPY --from=assets /usr/share/zoneinfo/Etc/UTC /usr/share/zoneinfo/Etc/UTC
COPY --from=assets /usr/share/zoneinfo/UTC /usr/share/zoneinfo/UTC
COPY --chown=65532:65532 app /app
ENTRYPOINT ["/app"]
~~~

This is an illustrative example; confirm paths, user, runtime, and other files for the specific distroless variant. If an application uses a specific glibc locale, copying only a timezone file does not create that locale. Use a variant containing appropriate data or package required locale components in a supported way.

Distroless may already include certain timezone data or trust stores depending on the variant. Inspect actual image contents and versions before duplicating copies or assuming files exist.

### 7.2. Scratch

Scratch has no default OS filesystem. When using scratch, every required file must be copied or generated in the Dockerfile, such as:

- Application binary.
- CA bundle if making HTTPS calls.
- Zoneinfo or required timezone files if the runtime relies on that data.
- Config files or writable directories required by the application.

Example with a Go application:

~~~dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build /out/server /server
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
ENV TZ=Etc/UTC
USER 65532:65532
ENTRYPOINT ["/server"]
~~~

In Go, if the application calls time.LoadLocation with a timezone name and the runtime image lacks zoneinfo, timezone data can be embedded using the time/tzdata package:

~~~go
import _ "time/tzdata"
~~~

This increases binary size but gives the application fallback timezone data without copying the entire zoneinfo directory. Check which timezone APIs the application actually uses and when tzdata updates occur.

Scratch does not provide OS locales. Nor does Go automatically apply full locale rules from LANG like some libc-based programs. If regional/language formatting is needed, the application must use appropriate libraries or manage those rules itself.

## 8. Setting Timezone and Locale by Runtime

Runtimes may use OS data or their own bundled data. Thus, the same TZ or LANG variable may not produce identical behavior across every application.

### 8.1. Java

Java uses the runtime's timezone database and locale data. Modern JDK versions include built-in locale and timezone data, though system configuration and native libraries can still influence certain behaviors. Java 18 and later use UTF-8 as the default charset per JEP 400 in most environments; older applications or specialized runtimes require verification.

The JVM can be configured explicitly:

~~~dockerfile
ENV TZ=Etc/UTC
ENTRYPOINT ["java", "-Duser.timezone=Etc/UTC", "-Dfile.encoding=UTF-8", "-jar", "/app/app.jar"]
~~~

If a Vietnamese default locale is needed, properties can be set:

~~~bash
-Duser.language=vi -Duser.country=VN
~~~

The default locale should not replace Locale.ROOT in technical operations like parsing identifiers, protocols, or fixed-format numbers. For display data, use formatter APIs with explicit locales to avoid process-wide configuration dependencies.

### 8.2. Node.js

Node.js supports the TZ variable on supported platforms and uses ICU for many internationalization features via Intl. Locale-based formatting capabilities depend on the ICU data shipped with the Node.js build.

You can check:

~~~bash
node -p "process.env.TZ"
node -p "process.versions.icu"
node -e "console.log(new Intl.DateTimeFormat('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh', dateStyle: 'full' }).format(new Date()))"
~~~

Pass explicit locale and timezone to Intl.DateTimeFormat when formatting for users, rather than relying on the container's default locale. When reading files, fs APIs return a Buffer if no encoding is specified; pass 'utf8' when decoding into a UTF-8 string.

### 8.3. Python

Python can use the OS locale for some APIs and uses zoneinfo for timezones. On Linux, zoneinfo typically reads system data; if absent, Python's tzdata package can serve as a fallback source.

Example:

~~~dockerfile
ENV LANG=C.UTF-8
ENV TZ=Etc/UTC
ENV PYTHONUTF8=1
ENV PYTHONIOENCODING=utf-8
~~~

Verify inside the application:

~~~python
import locale
import os
from datetime import datetime
from zoneinfo import ZoneInfo

print("LANG:", os.getenv("LANG"))
print("locale:", locale.setlocale(locale.LC_ALL, None))
print("default encoding:", __import__("sys").getdefaultencoding())
print("local time:", datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")))
~~~

PYTHONUTF8 enables UTF-8 mode in supported Python versions; PYTHONIOENCODING controls encoding for standard input/output. They do not automatically convert data files that already have another encoding. With Python zoneinfo, install tzdata when the image lacks system zoneinfo and the application uses timezone names.

### 8.4. .NET

.NET applications on Linux may require ICU for globalization operations such as string comparison, date/number formatting, and culture handling. If using a very minimal image, verify whether ICU and timezone data exist in the runtime image.

Setting DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 enables invariant globalization mode in certain .NET setups. This mode can reduce dependencies but restricts culture-specific behaviors; do not enable it if the application needs Vietnamese formatting, collation, or full globalization data.

Applications needing local timezones must also have appropriate timezone data. Test DateTime, DateTimeOffset, and TimeZoneInfo on the final image; prefer storing timestamps in UTC and using IANA timezones when converting for users.

### 8.5. Go

Go does not rely on OS locales to automatically format dates, numbers, and sorting across languages. Applications usually use explicit layouts for time.Format and supplemental libraries such as golang.org/x/text for locale, Unicode, or collation handling.

Timezones can come from TZ and zoneinfo data. With scratch, you can copy zoneinfo or embed the time/tzdata package. Do not assume setting LANG=vi_VN.UTF-8 causes all Go formatters to automatically switch to Vietnamese formatting.

## 9. Configuration in Dockerfile, Compose, and Kubernetes

### 9.1. Dockerfile

Defaults can be set in the image:

~~~dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
       locales tzdata ca-certificates \
    && sed -i '/^# vi_VN.UTF-8 UTF-8/s/^# //' /etc/locale.gen \
    && locale-gen vi_VN.UTF-8 \
    && rm -rf /var/lib/apt/lists/*

ENV LANG=vi_VN.UTF-8
ENV TZ=Etc/UTC

WORKDIR /app
COPY app.jar /app/app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

In this example, the default locale is Vietnamese while the operational timezone is UTC. These two choices are independent and can be combined as needed by the application.

### 9.2. Docker Compose

Compose can override environment variables per service:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    environment:
      LANG: vi_VN.UTF-8
      TZ: Etc/UTC

  report-worker:
    image: registry.example.com/team/report-worker:1.0
    environment:
      LANG: vi_VN.UTF-8
      LC_TIME: vi_VN.UTF-8
      TZ: Asia/Ho_Chi_Minh
~~~

The report-worker service uses local timezones for reporting logic. If the image lacks the vi_VN.UTF-8 locale or corresponding tzdata, setting environment variables alone will not supply the missing data.

Do not use environment variables to pass secrets. Locales and timezones are not secrets, while sensitive configs should be managed using appropriate secret/config mechanisms.

### 9.3. Kubernetes

A Pod can set environment variables for containers:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: report-api
  template:
    metadata:
      labels:
        app: report-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/report-api:1.0
          env:
            - name: LANG
              value: "vi_VN.UTF-8"
            - name: TZ
              value: "Etc/UTC"
~~~

Kubernetes passes environment variables into the container. It does not automatically install locale archives, tzdata, or ICU into the image. Dependencies must exist inside the image or be supplied appropriately per platform and operational policy.

If timezone data must be managed outside the image, prepared config data can be mounted, while controlling tzdata versions and access permissions. For most services, packaging required dependencies in the image produces more consistent deployments.

## 10. Verifying Locale, Timezone, and Encoding

### 10.1. Checking Environment Variables and OS Locales

In an image with a shell and locale utilities:

~~~bash
printenv | grep -E '^(LANG|LC_|LANGUAGE|TZ)='
locale
locale -a
~~~

- printenv shows the process's actual environment variables.
- locale displays the active locale applied to each category.
- locale -a lists locales recognized by libc.

If LANG is set but locale -a lacks that locale, configuration may be incomplete. On Alpine/musl, output and locale capabilities differ from glibc; interpret results according to the image's libc.

### 10.2. Checking Timezone

~~~bash
date
date -u
date '+%Y-%m-%dT%H:%M:%S%z'
readlink /etc/localtime
~~~

Compare date with date -u to inspect the displayed offset. Check /etc/localtime if the application or libc relies on it. If the image lacks date or readlink, run a test program in the build/test stage or inspect with appropriate tools.

For applications, also verify conversions between UTC and business timezones, especially across historical timezone transitions or daylight saving time boundaries.

### 10.3. Checking File Encoding

You can run:

~~~bash
file -bi input.csv
iconv -f ISO-8859-1 -t UTF-8 input.csv > output.csv
~~~

The iconv command only illustrates converting when the source encoding is known. Never guess encodings and batch-convert files, as that can corrupt data. Before converting, determine encoding from source contracts, metadata, or controlled sampling; retain originals and verify contents after conversion.

If a file is already UTF-8, no conversion is needed just because the container's locale differs. If an application receives UTF-8 over HTTP, confirm headers and how the driver/runtime decodes the payload.

### 10.4. Testing in the Final Runtime

Distroless or scratch images normally lack shell, locale, date, file, or iconv. The absence of debug commands cannot be treated as an application error. Create CI tests or a small separately built verification binary, then run the exact runtime image to confirm:

- Vietnamese characters are read and written intact.
- APIs return accurate Content-Type and Unicode payloads.
- Timestamps convert according to expected timezones.
- Sorting or number formatting uses the appropriate locale.
- The application does not depend on utilities present only in the build image.

## 11. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution Direction |
|---|---|---|
| Vietnamese text renders with corrupted characters | Source encoding and reading encoding mismatch | Identify actual encoding, standardize on UTF-8, and check data boundaries |
| LANG is set yet locale remains C | Locale was not generated or libc does not support it | Check locale -a, install/generate right locale, or choose compatible base |
| Number/date formatting differs from expected | Wrong default locale or category | Set explicit locale in application or needed category |
| Logs show skewed hours vs. other systems | Container uses a different timezone or app overrides timezone | Use UTC for logs and check timezone settings in application |
| TZ is set yet regional timezone fails | Missing tzdata/zoneinfo or runtime does not read TZ as expected | Install/copy tzdata and test with actual runtime |
| Python zoneinfo reports timezone not found | Missing system zoneinfo and tzdata package | Install OS tzdata or Python tzdata package |
| Java displays dates in unexpected locale | JVM default locale differs from expectations | Set locale in application or JVM properties; test formatters |
| .NET lacks cultures or formats differently | Missing ICU or invariant globalization is enabled | Supply appropriate ICU and disable invariant mode if needed |
| Alpine gives different results than Debian | Differences between musl and glibc or locale data | Test separately on Alpine; consider glibc base or app-level ICU |
| Scratch cannot locate timezone | No zoneinfo | Copy required data or embed tzdata in application |
| Only certain nodes display different times | Image, tzdata, or runtime out of sync across nodes | Pin image digests, synchronize rollouts, and track tzdata versions |

### Scenario 1: Corrupted Vietnamese Diacritics in Logs

An application reads a CSV from a legacy system whose source data uses Windows-1258 encoding, while the worker reads UTF-8 by default. Setting LANG=vi_VN.UTF-8 does not fix the input bytes. The solution is determining encoding from the source contract, converting cleanly to UTF-8 or configuring the parser to read the original encoding, and writing output as UTF-8.

### Scenario 2: Reports Off by One Day

A worker runs in UTC, yet business logic computes the current date in UTC while the report requires Vietnam local dates. Records near UTC midnight fall on a different calendar date in Vietnam time. Convert timestamps to Asia/Ho_Chi_Minh before determining the report date, while still storing the original instant in UTC.

### Scenario 3: Minimal Image Lacks Timezone Data

A binary runs in scratch and displays UTC properly, yet time.LoadLocation cannot find Asia/Ho_Chi_Minh. The image lacks zoneinfo. Copy timezone data from the build stage or embed the time/tzdata package in the Go binary, then retest on the final image.

## 12. Deployment Best Practices

1. **Standardize encoding:** use UTF-8 for source files, configs, APIs, and new exchange files; explicitly document encoding for legacy data sources.
2. **Use UTC for stored instants and logs:** convert to user timezones in the display or business layer.
3. **Use IANA timezone names:** avoid manually adding/subtracting fixed offsets for regional rules.
4. **Set locales according to need:** use C.UTF-8 when only UTF-8 is needed if supported by the base; use regional locales when the application genuinely needs regional formatting rules.
5. **Do not confuse environment variables with dependencies:** LANG does not generate locales, TZ does not install tzdata, and UTF-8 mode does not convert files.
6. **Check libc:** Debian/glibc and Alpine/musl have different locale models.
7. **Package required data for minimal images:** distroless and scratch may require copying timezone, CA, or library dependencies.
8. **Configure runtimes explicitly:** use formatter APIs with explicit locale/timezone for user-facing data.
9. **Keep services consistent:** pin image digests and update tzdata/base images systematically.
10. **Test the final image:** verify Unicode, TLS, timezone, locale, and application behavior after moving to a minimal runtime image.

## 13. Pre-Release Image Checklist

- Source code, Dockerfile, and configuration files have defined encodings.
- Input data has an explicit encoding contract; do not rely on LANG to guess bytes.
- Selected locale is available in the libc or runtime in use.
- LC_ALL does not unintentionally override specific locale categories.
- Timezones use IANA names matching business requirements.
- tzdata or zoneinfo is present in the runtime image if needed by libraries.
- Java, Node.js, Python, .NET, or Go have been verified for runtime-specific behavior.
- Logs and stored timestamps follow a unified convention.
- Distroless/scratch images have been tested without relying on a shell.
- Tests ran against the exact image digest intended for deployment.
- Base images and tzdata have update, scanning, and traceability procedures.

## 14. Conclusion

Locale, timezone, and encoding are three distinct settings. Locale determines language and regional rules; timezone converts instants into local time using rule databases; encoding specifies how characters map to bytes. Setting LANG, TZ, or encoding variables only works when libc, the runtime, and required data are already in place.

For backend services, UTC and UTF-8 are straightforward defaults to coordinate; regional locales should be selected when business logic or display output requires them. Debian/glibc, Alpine/musl, distroless, and scratch offer different levels of support, so inspect actual dependencies and package locales/tzdata appropriately. Java, Node.js, Python, .NET, and Go also handle locales and timezones in their own ways.

A well-prepared image must handle Unicode, data formatting, and time accurately in the final runtime environment itself. Test accented Vietnamese text, timezone conversions, date/time data, and runtime behavior prior to release to avoid bugs that surface only once containers run in production.
