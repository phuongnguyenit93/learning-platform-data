# Protecting Temporary Files, Logs, and Sensitive Data

Apache Tomcat is a servlet container serving Java web applications. Beyond Connectors, Servlet lifecycles, and WARs, an instance also reads and creates many files: temporary upload files, compiled JSPs, serialized sessions, access logs, application logs, and configurations containing credentials. If filesystem permissions are too broad or an application writes sensitive data to the wrong place, these files can become leakage sources or persistence points after an application is compromised.

**Protecting files is not just running `chmod` on one directory.** You need to know what data exists, who can read/write it, retention durations, backup destinations, and which paths are reachable over HTTP. In Tomcat 11, a sound design lets the Tomcat process **read code/configs without modifying them**, granting write permissions only to `logs`, `temp`, `work`, and genuinely required business storage areas.

This lesson focuses on protecting temporary files, logs, and secrets in Tomcat operations: `CATALINA_HOME`/`CATALINA_BASE`, Linux/Windows permissions, systemd/container sandboxing, multipart uploads, JULI/`AccessLogValve`, JNDI/TLS secrets, session/heap dumps, retention, testing, and production troubleshooting.

## 1. Threat model

### 1.1. Typical risks

| Risk | Example | Impact |
|---|---|---|
| Overly broad read permissions | Another OS user reads `server.xml`, logs, or keystores | Leaks DB passwords/tokens/PII |
| Overly broad write permissions | Tomcat suffers RCE and modifies `webapps` or `conf` | Plants malware, establishes persistence |
| Upload path traversal | Client-sent filename `../../conf/server.xml` | Overwrites files outside permitted zone |
| Leftover temporary files | Aborted upload or killed process | Data leakage, disk exhaustion |
| Logs containing secrets | Logging query strings, Cookies, Authorization headers | Leaks session IDs, API tokens |
| Unbounded log growth | Continuous debug/stack traces without retention | Disk full; upload/logging/JSP failures |
| Stolen dump files | Heap dump holds tokens or session objects | Exposes data present in RAM |
| Uncontrolled backups | Copying entire `CATALINA_BASE` to a public bucket | Replicates sensitive data |
| Symlinks and file races | Temp directory writable by multiple accounts | Escapes storage root |
| Tampered serialized data | Session persistence file written without authorization | State tampering / deserialization risks |

### 1.2. Defense in depth

A robust architecture combines:

1. **Dedicated service account** for Tomcat, never root or Administrator.
2. **Least privilege:** separating runtime permissions from deployment and administrative permissions.
3. **No public exposure** of temp files, logs, backups, certificates/keys, or diagnostics.
4. **Input validation:** enforcing filename, MIME/content, size, count, and path checks.
5. **Safe logging:** logging only permitted fields with pre-write redaction.
6. **Lifecycle management:** retention, cleanup, rotation, backups, and revocation.
7. **Monitoring:** free disk, inodes, old temp files, log growth, and file permissions.
8. **Testing:** running checks as the actual service identity, not only as an admin user.

No single Connector/Context attribute replaces these layered controls.

## 2. Map of Tomcat files and directories

### 2.1. Distinguishing CATALINA_HOME and CATALINA_BASE

- `CATALINA_HOME` points to the Tomcat installation, such as container `bin` and `lib`.
- `CATALINA_BASE` points to an instance's data and configuration: `conf`, `logs`, `temp`, `work`, and `webapps`.
- When instances are not separated, `CATALINA_BASE` typically equals `CATALINA_HOME`.

Linux example:

~~~text
/opt/tomcat/                       <- CATALINA_HOME
    bin/
    lib/

/srv/tomcat/base/                  <- CATALINA_BASE
    conf/
    lib/
    webapps/
    logs/
    temp/
    work/
~~~

Separating the two lets you upgrade Tomcat without directly altering instance configurations, while assigning distinct permissions to each area.

### 2.2. Access control table

| Location | Contents and sensitivity | Typically required write access |
|---|---|---|
| `HOME/bin`, `HOME/lib` | Container scripts/JARs, high privilege | Administrator/deployment pipeline |
| `BASE/conf` | `server.xml`, Contexts, Realms, secret refs | Administrator/config pipeline |
| `BASE/lib` | Shared JARs, JDBC drivers | Administrator |
| `BASE/webapps` | WARs, exploded applications | Deployment pipeline; not necessarily runtime |
| `BASE/logs` | JULI, access logs, stdout depending on setup | Tomcat/logging agent |
| `BASE/temp` | JVM temp files, multipart uploads in some cases | Tomcat |
| `BASE/work` | JSP generated code, per-app `workDir`, file sessions | Tomcat |
| Approved upload area outside webroot | Attachments, exports, documents | Only authorized service |
| Heap/core dump directory | RAM contents and diagnostics | Admin/incident response |
| Backups/archives | Copies of configs, logs, data | Restricted backup service |

### 2.3. Two distinct kinds of temporary directories

**JVM temp:** `java.io.tmpdir` is usually set by Tomcat startup scripts to `$CATALINA_BASE/temp`. Certain multipart operations or libraries use this location.

**Servlet context tempdir:** `jakarta.servlet.context.tempdir` is a `java.io.File` attribute provided by `ServletContext`. Tomcat typically creates it under `$CATALINA_BASE/work` unless `workDir` is configured on Context/Host.

~~~java
String jvmTemp = System.getProperty("java.io.tmpdir");

File servletTemp = (File) servletContext.getAttribute(
        "jakarta.servlet.context.tempdir");
~~~

Do not assume these two paths are always identical. With **embedded Tomcat**, startup scripts may not configure `java.io.tmpdir` automatically; the host program must manage the actual path.

### 2.4. Easily overlooked files

- `SESSIONS.ser` when Manager enables session persistence.
- JSP Java/class files generated by Jasper under `work`.
- Copied WAR files when Context enables `antiResourceLocking`.
- Logback/Log4j logs written outside `logs`.
- `catalina.out` or stdout redirected to logs by a service manager.
- `hs_err_pid*.log`, heap dumps, JFR recordings, or core dumps.
- Partially written CSV/PDF export files.
- Abandoned upload files from client disconnects.

Verify where files are **actually created**, rather than inferring solely from directory names.

## 3. Separating runtime, deployment, and admin rights on Linux

### 3.1. Why shouldn't Tomcat run as root?

If a WAR suffers a code execution vulnerability, malicious code inherits the privileges of the Tomcat process. Running as root expands impact across system configurations, other users' files, and other services.

Tomcat Security Considerations recommends a dedicated least-privilege account. This account should not allow remote SSH/interactive login unless needed.

### 3.2. Owner/group model

In a deployment that **disables `autoDeploy` and releases via a separate pipeline**, you can apply:

- `HOME`, `BASE/conf`, `BASE/lib`, `BASE/webapps`: owner `root`, group `tomcat`; runtime reads without modifying.
- `BASE/logs`, `BASE/temp`, `BASE/work`: owner `tomcat`; no world permissions.
- Secret files: readable only by admins and the required service; runtime WAR cannot replace them.
- Business data directories: separated from `webapps`, with per-service owner/ACLs.

If the organization relies on Tomcat Manager or Host `autoDeploy` for dynamic deployment, do not lock `appBase` write permissions without first updating the deployment workflow. Hardening must fit the deployment model.

### 3.3. Sample commands

Apply only after **verifying paths, groups, and service accounts** in staging:

~~~bash
sudo install -d -o tomcat -g tomcat -m 0700 \
  /srv/tomcat/base/logs
sudo install -d -o tomcat -g tomcat -m 0700 \
  /srv/tomcat/base/temp
sudo install -d -o tomcat -g tomcat -m 0700 \
  /srv/tomcat/base/work

sudo chown root:tomcat /srv/tomcat/base/conf
sudo chmod 0750 /srv/tomcat/base/conf

sudo chown root:tomcat /srv/tomcat/base/conf/server.xml
sudo chmod 0640 /srv/tomcat/base/conf/server.xml
~~~

These commands illustrate only **part** of permission configuration. Review all files in `conf`, certificates/private keys, parent directories, symlinks, and ACLs. Never run `chmod -R 777` or `chown -R tomcat` across all of Tomcat: doing so lets an attacker who compromises runtime modify code and configs.

### 3.4. Umask

`umask` limits permissions granted on newly created files. Tomcat 11 documentation notes that Unix startup scripts normally set `umask 0027`; Apache Tomcat Foundation's hardening examples use `007` with a dedicated owner/group model.

You may choose `UMask=0077` in systemd if only the service user needs to read new files. This is not mandatory everywhere: log collectors may require group-read ACLs. **Inspect actual files after creation** rather than checking the umask variable alone.

### 3.5. Verifying permissions along the full path

~~~bash
namei -l /srv/tomcat/base/conf/server.xml
ls -ld /srv/tomcat/base/{conf,lib,webapps,logs,temp,work}
stat /srv/tomcat/base/conf/server.xml
~~~

Parent directories must grant the service account necessary traverse permissions. `ls -l` may not reveal extended ACLs or bind-mount policies; use `getfacl` and check effective permissions where supported.

## 4. Windows, systemd, and containers

### 4.1. Windows Service and NTFS ACLs

On Windows, use NTFS ACLs instead of `chmod`. Principles:

- Windows Service runs under a low-privilege account, never Administrator.
- `conf`, `bin`, `lib`, and WARs are read-only at runtime.
- `logs`, `temp`, `work`, and genuinely required data stores are writable.
- Never grant Modify to `Everyone` or `Users` on Tomcat directories.
- Check inherited permissions from parent folders, service identities, and upload directories.

Read-only inspection commands:

~~~powershell
icacls "C:\Tomcat\base\conf"
icacls "C:\Tomcat\base\temp"
~~~

Do not bulk-modify ACLs on live systems before verifying accounts and inheritance.

### 4.2. systemd sandboxing

Additional options can be placed in the existing unit:

~~~ini
[Service]
User=tomcat
Group=tomcat
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/srv/tomcat/base/logs /srv/tomcat/base/temp /srv/tomcat/base/work
~~~

This is **not a complete unit file**. `ProtectSystem=strict` can prevent writing PID files, generating dumps, updating `appBase` on `autoDeploy`, or writing data elsewhere. Add write paths per inventory and test startup/shutdown/redeploy before adopting.

`PrivateTmp=true` isolates OS `/tmp`/`/var/tmp` and **does not automatically redirect** `java.io.tmpdir` if the JVM is configured with another path.

### 4.3. Tomcat in containers/Kubernetes

A container model can combine:

- Non-root container user.
- Read-only image filesystem.
- Secret mounts with controlled permissions and lifecycles.
- Dedicated writable volumes for temp/work and approved data.
- Ephemeral storage limits/quotas.
- Logs routed to stdout/stderr or a collector with clear retention.
- No mounting of host filesystems, Docker socket, or broad secret stores.

Enabling `readOnlyRootFilesystem` without mounting `temp`/`work` can break JSPs, uploads, or JVM temporary operations. Container isolation **does not** replace upload validation or log redaction.

## 5. Temporary files and copied web applications

### 5.1. Why is temp sensitive?

A temporary file can contain raw uploaded PDFs, CSV exports, images, internal reports, ID numbers, tokens, or decrypted payloads. Random filenames do not protect data if other accounts have read access.

For Servlet uploads, Tomcat may use `java.io.tmpdir` or a multipart-configured directory. For application APIs, libraries may use `ServletContext.TEMPDIR` or custom directories. Check actual locations.

### 5.2. antiResourceLocking

Per Tomcat Security Considerations, enabling `antiResourceLocking` can cause Tomcat to copy unpacked web applications into `java.io.tmpdir`, usually `CATALINA_BASE/temp` when launched via standard scripts.

This puts copies of code and resources inside the temp directory. Never enable `antiResourceLocking` thinking it "adds security"; it addresses resource-locking issues. When genuinely needed, lock down temp directory permissions appropriately.

### 5.3. Do not use arbitrarily shared temp directories

Staging directories writable by unrelated accounts invite races, symlink substitution, or cross-reading files. Use a dedicated directory owned by the service with tight permissions and secure random temp-file APIs.

Never place temp files beneath `CATALINA_BASE/webapps` to create direct download URLs. The web root is not a staging store for unvalidated files.

## 6. Multipart uploads: limits, naming, and cleanup

### 6.1. Multipart configuration

Example Jakarta Servlet on Tomcat 11:

~~~java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/upload")
@MultipartConfig(
    location="/srv/tomcat/base/temp/uploads",
    fileSizeThreshold=0,
    maxFileSize=10L * 1024 * 1024,
    maxRequestSize=12L * 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // doPost illustrated below.
}
~~~

| Attribute | Purpose |
|---|---|
| `location` | Directory where the container may create multipart temp files |
| `fileSizeThreshold` | Byte threshold above which parts spill to disk instead of RAM |
| `maxFileSize` | Maximum size of a single part |
| `maxRequestSize` | Maximum size of the entire multipart request |

The illustrative directory is an absolute Linux path that administrators must create beforehand. Proxies and frameworks may enforce separate request limits.

### 6.2. Never trust client-supplied filenames

Clients can send:

~~~http
Content-Disposition: form-data; name="file"; filename="../../conf/server.xml"
~~~

`Part.getSubmittedFileName()` is untrusted data. Never concatenate it directly into file storage paths. Use server-generated names (UUID/object ID); treat the original filename strictly as validated, escaped display metadata.

### 6.3. Application temp files and internal Part cleanup

Example handling inside `UploadServlet`:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

@Override
protected void doPost(HttpServletRequest request,
                      HttpServletResponse response)
        throws IOException, ServletException {

    Part part = request.getPart("file");
    Path staging = Path.of("/srv/tomcat/base/temp/uploads");

    // Staging must be pre-provisioned with strict ACLs.
    Path tmp = Files.createTempFile(staging, "upload-", ".part");

    try {
        try (InputStream in = part.getInputStream();
             OutputStream out = Files.newOutputStream(
                     tmp, StandardOpenOption.TRUNCATE_EXISTING)) {

            in.transferTo(out);
        }

        validateAndStoreApprovedUpload(tmp);
        response.setStatus(HttpServletResponse.SC_CREATED);

    } finally {
        try {
            Files.deleteIfExists(tmp);
        } finally {
            part.delete();
        }
    }
}
~~~

`validateAndStoreApprovedUpload` is an application-implemented method, **not a Tomcat API**. It must authenticate the caller, validate real content type and extensions, run malware scanning where appropriate, and persist only validated files in storage outside web root.

The container may hold one temporary multipart copy while the application creates another; clean up both `Part` and app-created temp files. If the JVM crashes, `finally` will not run: run an orphan cleaner targeting only app-owned files past a safe age threshold no longer tied to active requests.

### 6.4. Where to store validated files

Avoid:

~~~text
CATALINA_BASE/webapps/ROOT/uploads/file.jsp
~~~

Prefer:

~~~text
/srv/tomcat/base/temp/uploads/       <- unverified
/srv/app-data/attachments/           <- approved
/srv/tomcat/base/webapps/            <- code, no uploads
~~~

Downloads must enforce user/tenant authorization and emit proper MIME types, `Content-Disposition`, and `X-Content-Type-Options: nosniff` where appropriate.

### 6.5. Overall quotas

`maxFileSize` does not stop thousands of concurrent requests from filling the disk. Enforce quotas/rate limits, concurrency caps, disk/inode monitoring, and retention/cleanup. Never wipe all of `temp` while Tomcat is actively running.

## 7. Work directory and serialized sessions

### 7.1. JSPs compiled by Jasper

`CATALINA_BASE/work` can contain:

~~~text
work/
└── Catalina/
    └── localhost/
        └── shop/
            └── org/apache/jsp/
                ├── index_jsp.java
                └── index_jsp.class
~~~

This is not public web content. A reverse proxy alias or Context `docBase` mistakenly pointing to `work` can leak code/resources.

### 7.2. ServletContext tempdir

~~~java
File appTemp = (File) servletContext.getAttribute(
        "jakarta.servlet.context.tempdir");
~~~

The path depends on Context/Host `workDir`, usually under `CATALINA_BASE/work`. Never expose directory listings or its absolute path via public debug endpoints.

### 7.3. Session persistence

When `StandardManager pathname="SESSIONS.ser"` is enabled, serialized files can reside in the work directory if a relative path is used. Tomcat 11 documents `pathname=null` as the default, meaning sessions are not persisted across restarts by default.

Serialized sessions **are not encrypted**. They can contain user details, shopping cart objects, or private data. Never allow untrusted accounts to modify serialized files or read backups containing them.

### 7.4. Cleaning work in a controlled manner

Never delete JSP-generated files, session files, or scratch directories while requests are active. When cleanup is required: identify the Context, evaluate active sessions, stop/enter maintenance, preserve evidence if needed, remove only approved paths, then start and inspect logs.

## 8. Log sources in a Tomcat instance

| Type | Producer | Typical contents |
|---|---|---|
| JULI container logs | Tomcat internal logging | Startup, deploy, Connector failures |
| Access logs | `AccessLogValve` | Request metadata, status, duration |
| Application logs | SLF4J/Logback/Log4j/JUL | Exceptions, audit/business events |
| stdout/stderr | JVM and libraries | Stack traces, diagnostics |
| Reverse proxy/CDN | Edge/network tier | Public URLs, client addresses |
| JVM dumps | JVM/tooling | Heap, crash, thread data |

### 8.1. JULI does not manage all logs

Tomcat internally uses JULI, usually configured in `CATALINA_BASE/conf/logging.properties`. JULI may write to `AsyncFileHandler` and `ConsoleHandler` simultaneously. When console output redirects to `catalina.out`, messages can be written twice.

### 8.2. Access logs, catalina.out, and application logs are separate

`AccessLogValve` has its own pattern/rotation settings. `catalina.out` is produced by startup wrappers or service configs and does not automatically obey JULI's `maxDays`. Systemd/Kubernetes may route stdout into journald/container runtimes.

Logback/Log4j inside WARs can also log outside `CATALINA_BASE/logs`. Inventory every log destination rather than checking JULI configs alone.

## 9. AccessLogValve: avoiding logging tokens and personal data

### 9.1. Full request lines can leak secrets

Example request:

~~~http
GET /reset-password?token=DEMO_NOT_A_REAL_SECRET HTTP/1.1
~~~

If `AccessLogValve` records `%r` (request line) or `%q` (query string), tokens flow into local logs, collectors, search indexes, and backups. Beyond restricting log permissions, it is better to **keep secrets out of URLs in API design**.

Fields to avoid or tightly control: `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, session IDs, OTP/password/reset tokens, request bodies, and `Referer` containing sensitive URLs.

### 9.2. Minimalist pattern

Example inside `Host` in `server.xml`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       rotatable="true"
       maxDays="14"
       encoding="UTF-8"
       pattern="%a %t &quot;%m %U %H&quot; %s %b %{ms}T" />
~~~

| Token | Meaning |
|---|---|
| `%a` | Remote IP address |
| `%t` | Timestamp |
| `%m` | HTTP method |
| `%U` | URL path, without query string |
| `%H` | HTTP protocol |
| `%s` | Status code |
| `%b` | Response body bytes, excluding HTTP headers |
| `%{ms}T` | Processing time in **milliseconds** |

**Important detail:** In Tomcat 11, `%D` measures time in **microseconds**, not milliseconds. Use `%{ms}T` when milliseconds are desired.

`%U` does not scrub sensitive data embedded **inside path segments**. If an endpoint places secrets in path segments, redesign the API or add log normalization/redaction before writing.

### 9.3. Fields not to enable by default

~~~text
%r                    -> full request line
%q                    -> query string
%S                    -> session ID
%{Authorization}i      -> Authorization request header
%{Cookie}i             -> Cookie request header
%{Set-Cookie}o         -> Set-Cookie response header
%{JSESSIONID}c         -> session cookie
~~~

The `common` pattern includes `%r`; `combined` adds `Referer` and `User-Agent`. Do not assume those presets fit every application's data-protection policy.

### 9.4. Reverse proxies and client IPs

`%a` may record the reverse proxy IP instead of the client IP depending on topology. When client IPs are needed, configure `RemoteIpValve` with a list of trusted proxies. Never treat client-supplied `X-Forwarded-For` headers from the Internet as authoritative.

IP addresses may be considered personal data; enforce matching retention, read controls, and masking.

## 10. JULI logging.properties, log levels, and retention

### 10.1. Handler configuration

In `CATALINA_BASE/conf/logging.properties`:

~~~properties
1catalina.org.apache.juli.AsyncFileHandler.level = INFO
1catalina.org.apache.juli.AsyncFileHandler.directory = ${catalina.base}/logs
1catalina.org.apache.juli.AsyncFileHandler.prefix = catalina.
1catalina.org.apache.juli.AsyncFileHandler.maxDays = 14
1catalina.org.apache.juli.AsyncFileHandler.encoding = UTF-8
~~~

This configures only one handler already declared in `handlers`/`.handlers`, not a complete `logging.properties` file. Effective verbosity also depends on logger-specific levels.

Per Tomcat 11 documentation, JULI file handlers default to **90-day retention**; `maxDays ≤ 0` means keep indefinitely. `14` is illustrative; choose based on security and audit policies.

### 10.2. Limiting FINEST and duplicate logs

`FINE`, `FINER`, and `FINEST` help during diagnostics but increase disk/CPU load and the risk of printing sensitive metadata. Enable them narrowly for a bounded time, then revert.

Writing simultaneously to `AsyncFileHandler` and `ConsoleHandler` can duplicate messages into `catalina.out` under certain launch methods. Audit the pipeline to prevent duplicate logs and mismatched retention.

### 10.3. App loggers are not fully managed by JULI

A WAR using Logback/Log4j may write to:

~~~text
/srv/app-data/logs/orders.log
/var/log/orders/application.log
~~~

Audit separate app logging configs, exception handlers, HTTP client wire logs, database logging, and log-collector sidecars.

## 11. Redaction: log only required fields

### 11.1. Allowlist-based event logging

Example with `java.util.logging`:

~~~java
import java.util.logging.Level;
import java.util.logging.Logger;

private static final Logger LOGGER =
        Logger.getLogger(OrderServlet.class.getName());

LOGGER.log(Level.INFO,
        "event=order-created requestId={0} result={1}",
        new Object[] { requestId, "SUCCESS" });
~~~

`requestId` must be generated by the app or validated for format and length. When user/tenant IDs are needed, consider pseudonymization and retention. Never log passwords, tokens, or full sensitive objects.

### 11.2. Unsafe patterns

~~~java
LOGGER.info("Authorization=" +
        request.getHeader("Authorization"));

LOGGER.info("Cookie=" +
        request.getHeader("Cookie"));

LOGGER.info("Full URL=" +
        request.getRequestURL() + "?" + request.getQueryString());
~~~

Beyond headers, exceptions can contain connection strings or URLs with passwords/queries. `LOGGER.log(Level.SEVERE, "Failure", ex)` does not automatically mask sensitive substrings inside exception messages.

### 11.3. Redacting at the source beats redacting at the collector

Collectors can mask strings via regex, yet local files, queues, or earlier copies may already hold secrets. Regexes can also miss encoded variants or new formats.

Prefer **never logging secrets at the source**, using collector filters as a secondary safeguard. Test with dummy data and inspect the entire pipeline, including proxy logs.

### 11.4. Preventing log injection

Uploaded filenames, `User-Agent`, and request fields can contain control characters. JSON logs should use a standard serializer for escaping and enforce length limits rather than raw string concatenation. `AccessLogValve` has documented escaping rules, but do not assume every app logger behaves identically.

## 12. Log rotation, retention, and disk capacity

### 12.1. Distinguishing rotation from retention

- Rotation: rolling the active file to a new file by time or size.
- Retention: keeping old logs for a defined duration.
- Archival: shipping closed logs to centralized storage.
- Deletion: purging after the retention period when no evidence hold applies.

In Tomcat 11, `AccessLogValve` defaults to `rotatable=true`, yet `maxDays=-1` if unspecified, meaning **old logs are not deleted automatically by age**.

### 12.2. No single maxDays covers every source

| Log | Mechanism to inspect |
|---|---|
| `AccessLogValve` | `rotatable`, `fileDateFormat`, `maxDays` |
| JULI `AsyncFileHandler` | Handler `maxDays` |
| `catalina.out` | Startup wrapper or OS rotation |
| App Logback/Log4j | Framework rolling appender |
| `journald`/container stdout | Service manager/logging driver |
| Reverse proxy/CDN | Edge policy |

Never configure two conflicting rotation tools on the same file. `copytruncate` in `logrotate` can drop data between copy and truncate; prefer tested rotate/reopen mechanisms.

### 12.3. Protecting availability

Log spam can fill a filesystem shared with `temp`/`work`, causing upload/JSP failures and further logging errors.

Monitor disk bytes/inodes, log growth, temp file counts, heap dump sizes, and failure counters. Use separate quotas/volumes when appropriate. Never blindly delete an open active log file: it may not free disk space immediately and destroys evidence.

### 12.4. Privacy and backups

Retention for access, debug, audit, and incident logs should differ. When shipping to SaaS/search indexes, enforce region controls, encryption, read access controls, snapshots/backups, and deletion schedules per policy.

## 13. Secrets in configuration, JNDI, and TLS

### 13.1. Places that can hold credentials

- `conf/server.xml`, `context.xml`, Context descriptors.
- `conf/tomcat-users.xml` if administrative accounts exist.
- `WEB-INF/classes` framework configuration files.
- JNDI datasources, JDBC, and message broker credentials.
- Environment variables and JVM system properties.
- TLS keystores, private keys, and password files.
- CI/CD variables, deployment scripts, and backups.

Never commit passwords/tokens/private keys to repositories or package secrets into public WARs.

### 13.2. Placeholders are not a secret manager

Conceptual JNDI configuration example:

~~~xml
<Context>
    <Resource name="jdbc/AppDB"
              auth="Container"
              type="javax.sql.DataSource"
              username="${db.user}"
              password="${db.password}" />
</Context>
~~~

This snippet is not runnable by itself: it omits URL/driver/pool settings and **requires a configured Tomcat property source/system-property resolver** to substitute placeholders. Do not assume Tomcat automatically resolves every OS environment variable inside XML.

Use a secret manager or OS-managed files with strict ACLs. Avoid passing passwords via `-D...` flags if tools/process listings can inspect command lines.

### 13.3. Environment variables still carry risk

Env vars prevent accidental Git commits, yet remain exposed via process inspection, container metadata, debug dumps, and startup logs. Never dump the full environment on errors.

### 13.4. Keystores and rotation

TLS keystores/truststores, private keys, CA certificates, and password sources require minimal owner/ACLs, protected backups, and rotation schedules. A keystore password **does not replace file permissions**.

When rotating a DB secret, connection pools or SSL contexts may not reload automatically. Maintain an overlap workflow, reload/restart, test new connections, revoke old credentials, and log audits without secret values.

## 14. Heap dumps, crash dumps, and sessions are also sensitive data

### 14.1. Heap dumps can retain secrets in RAM

A heap dump can contain:

- Passwords/tokens in `String`, `char[]`, or caches.
- `HttpSession` contents.
- Parts of request bodies, file uploads, or exports.
- JDBC connection parameters.
- Business objects holding personal data.

A heap dump is not an ordinary log. It can be **even more** sensitive than application logs because it snapshots live memory at capture time.

### 14.2. If enabling OOM heap dumps, choose an isolated location

Example JVM flags:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/srv/tomcat/secure-dumps
~~~

`secure-dumps` must exist beforehand with very tight permissions and ample capacity. A single dump can be gigabytes and fill a filesystem without quotas.

JFR files, core dumps, `hs_err_pid*.log`, and thread diagnostics also need inventory, access controls, and retention. Never upload heap dumps to public analyzer websites or attach them to unprotected tickets.

### 14.3. Never create public debug endpoints

Never build servlets returning:

- Full environment variables or system properties.
- Directory listings of `conf`/`temp`/`work`.
- Session object graphs.
- Keystore paths/passwords.
- Thread/heap dumps or full internal stack traces.

Tomcat Manager/JMX are high-privilege management surfaces requiring restricted access, TLS, roles, and network ACLs. Use diagnostics only with a clear purpose, accountable owner, and retention limit for collected evidence.

### 14.4. Session persistence is not encryption

The `SESSIONS.ser` file written when `StandardManager` configures `pathname` can hold sensitive data. Protect the file, backups, and write permissions because deserializing untrusted tampered files is dangerous. Never let users with upload privileges overwrite serialized session files.

## 15. Path traversal, symlinks, and archive extraction

### 15.1. File paths from requests are untrusted data

Dangerous inputs:

~~~text
../../conf/server.xml
..\..\logs\catalina.log
%2e%2e%2f...
~~~

Never concatenate such inputs onto a storage root and call `Files.readAllBytes` or `Files.copy`. Instead:

1. Read the storage root from trusted configuration.
2. Store files under server-generated object IDs/names.
3. Use `Path` and filesystem APIs instead of manual string concatenation.
4. Check normalized/canonical paths and symlink policies.
5. Enforce OS ACLs so the process cannot write outside permitted zones.
6. Check authorization on every download, not only at upload time.

Checking once and opening later can suffer races in directories writable by other accounts. Restrict directory permissions at the OS level, not solely via string checks.

### 15.2. Zip Slip and compression bombs

When extracting ZIP/TAR archives, entries may carry names like `../conf/...` or absolute paths. Verify each entry stays within the extraction root, reject symlinks/hardlinks outside policy, and cap entry count, total **post-extraction** bytes, nesting depth, and processing time.

A tiny ZIP can expand enormously. `maxRequestSize` is insufficient to prevent disk exhaustion from archive expansion.

### 15.3. Never enable allowLinking casually

Tomcat Resources include `allowLinking`, defaulting to `false`. Tomcat Security Considerations warns that enabling it on case-insensitive filesystems (like Windows) can bypass protections and allow direct access to `WEB-INF`.

Never set `allowLinking=true` simply to "enable a shortcut" without risk analysis. If external files outside `docBase` are required, use a scoped, permissioned, and tested resource-mapping mechanism.

## 16. Cleanup, retention, and incident response

### 16.1. Temp file cleanup must respect lifecycle

An orphan cleaner needs to know:

- Which directory it is allowed to operate in.
- File prefixes/types owned by the application.
- Minimum unmodified age before treating a file as orphaned.
- Whether any process/request still holds the file open.
- Whether unusual symlinks or mounts exist.
- Whether files are preserved under an incident evidence hold.

Never delete all of `$CATALINA_BASE/temp` or `work` while the server is running. Never delete `logs` if audit/forensic retention applies.

### 16.2. Deletion does not guarantee secure erasure

`Files.delete` or `rm` usually unlinks directory entries without guaranteeing bytes cannot be recovered from SSDs, snapshots, or backups. Do not promise `shred` securely wipes data across all cloud volumes/SSDs.

For sensitive data, rely on encryption-at-rest, key management, crypto-erasure where appropriate, retention policies, and backup purge capabilities.

### 16.3. When credentials are found in logs

A minimal runbook:

1. Identify secret type, leak scope, and where copies landed.
2. Stop the application from writing further secrets.
3. Restrict access to exposed logs/files.
4. Revoke/rotate affected tokens, passwords, sessions, or keys.
5. Preserve evidence per investigation procedures.
6. Check log collectors, backups, CI/CD, tickets, and chats for copies.
7. Assess impacted users/systems and notification obligations.
8. Add redaction and permission tests to prevent recurrence.

**Deleting logs without revoking exposed secrets is insufficient.**

### 16.4. Backups must classify data

You do not necessarily need to back up all of `CATALINA_BASE`. A clean design can:

- Back up configurations and released artifacts.
- Back up durable business data.
- Retain audit logs under separate retention.
- Exclude temporary/orphan files of no recovery value.
- Deliberately decide whether to back up session persistence or dumps.
- Encrypt and restrict access to backups/snapshots.

On restore, never reintroduce previously revoked credentials back into production.

## 17. Monitoring and permission audits

### 17.1. Metrics to watch

| Metric | Meaning |
|---|---|
| Free bytes and filesystem usage | Detects approaching disk exhaustion |
| Free inodes | Detects inability to create files despite free bytes |
| File count and bytes in temp/uploads | Detects orphans or upload floods |
| Oldest temp file age | Evaluates cleanup health |
| Log growth per minute | Detects log spam or excessive debug output |
| Write failures / access denied | Detects permission mismatches or disk faults |
| New heap/core dumps | Signals newly created sensitive artifacts |
| File mode/owner drift | Detects unauthorized permission changes |
| Credential/certificate expiry | Schedules proactive rotation |

### 17.2. Read-only Linux inspection commands

~~~bash
ls -ld /srv/tomcat/base/{conf,webapps,logs,temp,work}
stat /srv/tomcat/base/conf/server.xml
namei -l /srv/tomcat/base/conf/server.xml

df -h /srv/tomcat/base
df -i /srv/tomcat/base

du -sh /srv/tomcat/base/logs /srv/tomcat/base/temp
find /srv/tomcat/base/temp -maxdepth 1 -type f -printf '%f\n'
~~~

Running `find` and `du` on large trees increases I/O; scope carefully and schedule appropriately. Never convert these into `find ... -delete` without dry-runs, ownership/TTL criteria, and approval.

### 17.3. Verifying no HTTP accessibility

Confirm:

- No URL reaches `conf/server.xml`, logs, or heap dumps.
- Proxies do not alias into `work`/`temp`/`logs`.
- Context `docBase` never points to `CATALINA_BASE` or parent directories holding secrets.
- Directory listings never expose sensitive data.
- Download endpoints enforce authorization and reject arbitrary file paths.
- `allowLinking` cannot escape resource boundaries.

Never use real secrets as test data; use dummy markers only in controlled environments.

## 18. Hands-on exercise: auditing a Tomcat instance

### 18.1. Context

Assumed layout:

~~~text
/opt/tomcat/                    <- CATALINA_HOME
/srv/tomcat/base/               <- CATALINA_BASE
/srv/app-data/attachments/      <- approved uploads
~~~

The `/orders` app uses JSPs, accepts PDF uploads, writes access logs, and uses a JNDI DataSource. Goal: runtime cannot modify WARs/configs, and other accounts cannot read temp/logs/credentials.

### 18.2. Step 1: inventory

For each directory, record:

~~~text
path:
owner/group:
readers:
writers:
sensitive data types:
retention:
backup:
cleanup owner:
alert threshold:
~~~

Do not change permissions before knowing where the app legitimately needs write access.

### 18.3. Step 2: check runtime permissions

Use `namei -l`, `stat`, `icacls`, or matching ACL tools. Confirm:

- Tomcat can read configs but cannot modify `server.xml`.
- Cannot write `lib`/`webapps` when deployed via separate pipeline.
- Can create files in `logs`, `temp`, and `work`.
- Unrelated accounts cannot read upload staging.
- Log collectors can read only necessary logs.

### 18.4. Step 3: test a dummy query token

~~~bash
curl -i \
  'http://localhost:8080/orders/health?test_token=FAKE_TOKEN_ONLY'
~~~

Inspect the access log: if the pattern uses `%U` without `%q`/`%r`, the dummy query marker should not appear **in the request path field** of `AccessLogValve`.

Still check application logs, proxy logs, and collectors, since other layers may record query strings. Never put real credentials into URLs or shell history.

### 18.5. Step 4: upload tests

Using non-sensitive files, verify:

1. Files exceeding `maxRequestSize` are rejected.
2. Filenames with `../` cannot alter storage paths outside staging.
3. Unapproved files have no public URL.
4. Approved files are saved under server-generated IDs.
5. Failed validation cleans up temp files.
6. Client aborts/host crashes leave orphans handled by cleanup policy.
7. Download endpoints require authorization.

### 18.6. Step 5: logs and backups

Check rotation separately for `AccessLogValve`, JULI, `catalina.out`/journald, and application loggers. Compare retention and disk alerts.

Verify secret property sources resolve cleanly without printing secret values to logs. Confirm backups do not sweep up temp/heap dumps indiscriminately and can restore required configs/data.

## 19. Common troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| `AccessDeniedException` on upload | Wrong ACL/owner or blocked by systemd sandbox | Service account, staging path, `ReadWritePaths` |
| JSP fails to compile | Work directory not writable or disk full | `workDir`, filesystem, inodes |
| Temp files linger too long | Cleanup bug, client abort, process crash | TTL, owner, orphan cleaner |
| Missing JULI logs | Wrong handler/path/permissions/log level | `logging.properties`, startup output |
| `catalina.out` grows endlessly | No OS rotation configured | Launcher, systemd/journald policy |
| Access log leaks tokens | Pattern has `%r`/`%q` or URL path holds secret | Fix API, pattern, revoke tokens |
| Logs written twice | Both `ConsoleHandler` and file handler active | Check handler pipeline |
| Cannot read DB secret | Wrong property source/permissions | Config resolution, ACLs; avoid printing values |
| Rotated secret yet app uses old credentials | Pool/component has not reloaded | Reconnect/restart/rotation runbook |
| Session file holds PII | Persistence enabled | Restrict file/backup permissions |
| Heap dump fills drive | Dump path shares volume without quotas | Separate directory, quotas, retention |
| URL serves temporary files | Misconfigured proxy alias/`docBase`, file in web root | Remove mapping and investigate leak |
| Runtime modifies WAR | Service has overly broad write rights | Separate runtime and deploy accounts |
| Disk still full after deleting log | Open file descriptor or snapshot remains | Check open handles and rotation |
| Works as Windows admin, fails as service | Insufficient NTFS ACL for service account | `icacls` and effective permissions |

## 20. Production checklist

Before going live:

1. Tomcat runs under a dedicated service account, not root/Administrator.
2. Exact `CATALINA_HOME` and `CATALINA_BASE` are identified.
3. Runtime cannot modify `conf`, `lib`, or WARs when unnecessary.
4. `logs`, `temp`, and `work` have tight owners/ACLs granting only necessary write access.
5. Umask/NTFS ACLs/container permissions are tested under the real account.
6. `java.io.tmpdir` is distinguished from `jakarta.servlet.context.tempdir`.
7. Multipart uploads enforce size caps, dedicated staging, and server-generated filenames.
8. Aborted temp files and orphan cleaning are handled.
9. Unverified uploaded files never reside inside `webapps` or public static paths.
10. Path traversal/symlink/Zip Slip protections are tested.
11. `allowLinking` is not enabled outside approved requirements.
12. Access logs never record query tokens, Cookies, Authorization headers, or session IDs.
13. App logs enforce redaction/structured logging and limit debug levels.
14. JULI, access, application, stdout, and proxy logs have distinct retention policies.
15. Alerts monitor disk/inodes/log growth/temp age.
16. No credentials are hardcoded in source/WARs or committed to repositories.
17. Secret property resolvers/file permissions/rotations are verified.
18. Keystores/private keys/DB credentials have proper ACLs and backups.
19. Heap dumps, core dumps, and session files are protected as sensitive data.
20. Backups have encryption, retention, and tested restores.
21. Cleanup never deletes active in-flight files or preserved evidence.
22. Systemd/container sandboxing does not accidentally block required writable paths.
23. Runbooks exist for token leaks, disk full, and secret compromise.
24. Permission drift and deployment changes are audited periodically.

## 21. Summary

Protecting **temporary files, logs, and sensitive data** is about controlling the entire data lifecycle, not just toggling a single permission bit. `temp` and `work` can hold uploads, generated JSPs, or serialized sessions; `logs` can hold tokens/PII if the app or `AccessLogValve` is misconfigured; `conf` and secret sources can contain privileged credentials.

Production design should separate **code/config read access** from **runtime write access**, keep temp files non-public, avoid logging secrets at the source, enforce clear rotation/retention/cleanup/backup policies, and verify on the actual OS/container identity. Whenever a secret leak is detected, both stop ongoing leakage and revoke/rotate exposed credentials.

Final principle: **least privilege, minimal sensitive data, sound retention, continuous monitoring, and testing realistic failure paths**.

## References

- [Apache Tomcat 11.0.29 – Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html): filesystem permissions, umask, temp, upload, `antiResourceLocking`, `allowLinking`, and sensitive data.
- [Apache Tomcat 11.0.29 – Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html): JULI, `AsyncFileHandler`, `ConsoleHandler`, log retention, and `logging.properties`.
- [Apache Tomcat 11 – The Valve Component](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): `AccessLogValve`, `%U`/`%r`/`%q`/`%{ms}T` patterns, rotation, and `maxDays`.
- [Apache Tomcat 11 – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): `workDir`, `ServletContext` tempdir, and web resources.
- [Apache Tomcat 11 – Manager Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/manager.html): `StandardManager` persistence, `pathname`, and session handling.
- [Apache Tomcat 11 – JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html): JNDI resources and DB configuration.
- [Apache Tomcat 11 – Introduction](https://tomcat.apache.org/tomcat-11.0-doc/introduction.html): `CATALINA_HOME`/`BASE` and `logs`/`temp`/`work` directories.
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html): multipart, `ServletContext` tempdir, and lifecycle.
- [OWASP Cheat Sheet – File Upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): controlling filenames, types, and storage locations.
- [OWASP Cheat Sheet – Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding sensitive data logging and log injection.
