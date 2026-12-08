# Downloading Resources with get and Verifying Checksums

## Goal

In a Java build, Ant often needs to download libraries, tools, or resource bundles from a server before compiling and packaging. The `get` task downloads content from a URL to the filesystem. After downloading, the `checksum` task can compute or verify the file's hash to detect corrupted data or mismatches against an expected value.

A reliable download workflow typically includes the following steps:

1. Identify the URL, version, and destination filename.
2. Create the storage directory and download the resource using `get`.
3. Obtain the published checksum for that exact resource version.
4. Use `checksum` to recompute the hash of the downloaded file.
5. Compare against the expected checksum and fail the build on mismatch.
6. Pass only verified resources into the classpath or subsequent packaging steps.

`get` and `checksum` solve two different problems. A successful download only indicates that Ant received data from the URL; it does not prove the content matches the intended release. Conversely, computing a checksum without a trusted reference value only produces a fingerprint of the current file without verifying its origin.

## 1. Downloading a File with the get Task

### 1.1. Basic Structure

The `get` task accepts a source URL via the `src` attribute and a destination path via the `dest` attribute:

~~~xml
<get src="https://downloads.example.org/tools/tool.zip"
     dest="build/downloads/tool.zip"/>
~~~

- `src` is the URL of the resource to download.
- `dest` is the destination file or directory on the machine running Ant.

If `dest` is a file path, Ant saves the content to that exact file. If downloading multiple URLs using a resource collection, `dest` must be a directory so Ant can save each resource.

Declare the download directory as a property for reuse:

~~~xml
<property name="download.dir" location="build/downloads"/>
<property name="tool.url" value="https://downloads.example.org/tools/tool.zip"/>
<property name="tool.file" location="build/downloads/tool.zip"/>

<target name="download">
    <mkdir dir="${download.dir}"/>
    <get src="${tool.url}" dest="${tool.file}"/>
</target>
~~~

The `mkdir` task ensures the destination directory exists before writing the file. Defining the URL, directory, and filename as properties makes it easy to change versions or storage locations without editing multiple lines in the buildfile.

### 1.2. URLs and Protocols

The Get task uses URL schemes supported by the Java runtime. Common protocols include HTTP, HTTPS, FTP, and JAR URLs. For resources downloaded from the Internet or an internal repository, HTTPS is usually the appropriate choice to protect data in transit.

Example:

~~~xml
<get src="https://repo.example.org/releases/library-2.4.jar"
     dest="build/downloads/library-2.4.jar"/>
~~~

The destination filename does not have to match the last segment of the URL. You can name it according to project conventions for easier reference in later targets.

If the URL contains a query string or an ambiguous resource name, specify `dest` as an explicit file path rather than relying on a filename inferred from the URL.

### 1.3. Downloading Multiple URLs

You can pass multiple URLs via a resource collection nested inside the get task:

~~~xml
<get dest="build/downloads">
    <url url="https://repo.example.org/lib/core-2.4.jar"/>
    <url url="https://repo.example.org/lib/adapter-2.4.jar"/>
    <url url="https://repo.example.org/lib/codec-2.4.jar"/>
</get>
~~~

Ant downloads the resources into the destination directory. By default, filenames are taken from the last path segment of each URL. When you need to rename files or reorganize output paths, you can use a nested mapper inside get.

For a fixed-version list of libraries, declaring each URL explicitly makes it clear to readers exactly which artifacts the build depends on. For large or frequently changing lists, URLs can be managed in a configuration file and used to construct an appropriate resource collection.

## 2. Common Options of get

### 2.1. Showing Download Progress

The `verbose` attribute enables progress output:

~~~xml
<get src="${tool.url}"
     dest="${tool.file}"
     verbose="true"/>
~~~

When verbose is enabled, Ant displays dots as data is downloaded. This is helpful when downloading large files and you want to see that the task is still making progress.

The `quiet` attribute limits logging primarily to errors. When diagnosing builds, keep logs clear enough to see which URL failed and which file the task was downloading.

### 2.2. Handling Download Errors

By default, a download failure fails the build. The `ignoreerrors` attribute can change that behavior:

~~~xml
<get src="${tool.url}"
     dest="${tool.file}"
     ignoreerrors="false"/>
~~~

For libraries required to compile or package, let download errors fail the build. If `ignoreerrors="true"` is enabled, Ant logs the error and continues running; subsequent targets may then fail with confusing errors because a dependency file is missing or incomplete.

Only ignore errors when the resource is genuinely optional and downstream targets already handle the absence of that file.

### 2.3. Retry Count and Maximum Download Time

The get task supports `retries` and `maxtime` attributes:

~~~xml
<get src="${tool.url}"
     dest="${tool.file}"
     retries="3"
     maxtime="300"/>
~~~

- `retries` specifies the number of attempts to open the URL. The default value is 3.
- A value of `retries="1"` means try only once, with no retries.
- A value of `retries="0"` means perform no download attempts at all.
- `maxtime` limits the time for a download in seconds. The default value of 0 means no limit.

Retries help handle transient network interruptions. Time limits prevent builds from hanging indefinitely when a server or connection stalls. Choose a duration suitable for the expected file size and network speed.

### 2.4. Downloading Only When the Server Copy Is Newer

The `usetimestamp="true"` attribute tells Ant to compare the local file's timestamp with the timestamp from the HTTP server:

~~~xml
<get src="${tool.url}"
     dest="${tool.file}"
     usetimestamp="true"/>
~~~

If the local file does not exist yet, Ant downloads the resource. If the file exists and the server's version is not newer according to the HTTP timestamp, the download can be skipped. When downloaded, the local file's timestamp is set to match the server's timestamp.

This option works only for HTTP downloads. It relies on timestamp metadata provided by the server and does not verify content via checksum.

Do not use timestamps as proof that the local file is the right version. A server may not provide reliable timestamps, or contents may change without the timestamp reflecting it as expected. Where integrity matters, still verify the checksum after downloading.

### 2.5. Skipping If the Destination File Already Exists

The `skipexisting="true"` attribute instructs Ant to skip files that already exist on the filesystem:

~~~xml
<get src="${tool.url}"
     dest="${tool.file}"
     skipexisting="true"/>
~~~

This is a simple existence check. Ant does not verify whether the existing file has the right content, version, or checksum.

If the download directory might contain old or corrupted files, do not rely on skipexisting as a verification mechanism. You can re-download based on timestamp or an appropriate overwrite policy, and then always run checksum verification.

### 2.6. HTTP Cache and Gzip

Additional options:

- `httpusecaches` controls the caching hint at the `HttpURLConnection` layer; this is only a hint to the runtime and proxies, not a guarantee that caching is always enabled or disabled.
- `tryGzipEncoding` allows Ant to request gzip-encoded content when supported by the server and decompress it during download. This option can automatically decompress content such as `.tar.gz`; consider the output filename and expected format carefully.

Do not enable these options by default merely for speed. Use them when you understand server behavior, resource format, and how downstream tasks consume the downloaded file.

### 2.7. Authentication and HTTP Headers

Get can send a username and password using Basic authentication. This authentication method should only be used over HTTPS because Basic credentials are not encrypted by the authentication scheme itself.

Custom headers can be sent using nested `header` elements:

~~~xml
<get src="https://repo.example.org/private/tool.zip"
     dest="build/downloads/tool.zip">
    <header name="Authorization" value="Bearer TOKEN_VALUE"/>
</get>
~~~

The example only illustrates structure. Never hardcode real tokens into a buildfile committed to a repository. Retrieve secrets from a secret management system or credential injection mechanism provided by the build environment.

Since Ant 1.10.13, the `authenticateOnRedirect` attribute controls whether credentials are resent when following redirects to a new location; the default is false. Enable it only when the redirect target is trusted and credential forwarding is intentional.

## 3. What Is a Checksum?

A checksum is a hash value computed from the byte content of a file. The same algorithm and identical content produce the same checksum value; changing the content typically changes the hash value.

Checksums are commonly used to:

- Detect corrupted or altered downloaded files.
- Compare a local file against a value published by the distributor.
- Check whether a cached library still has the expected content.
- Confirm a copied or transferred file was not inadvertently modified.

A checksum does not itself describe a library's name, version, license, or publisher. That information must be recorded separately in dependency configuration or project metadata.

### 3.1. Hash Algorithms

The `checksum` task defaults to MD5 if no algorithm is specified. However, MD5 and SHA-1 are no longer suitable for purposes requiring collision resistance in security-sensitive contexts.

For new resources, choose SHA-256 or SHA-512 if supported by both the publisher and the JDK:

| Algorithm | Digest Length | Usage Recommendation |
|---|---:|---|
| MD5 | 128-bit | Avoid for security checks |
| SHA-1 | 160-bit | Avoid for security checks |
| SHA-256 | 256-bit | Common choice for integrity verification |
| SHA-512 | 512-bit | Usable when the system publishes matching digests |

The algorithm used for verification must match the algorithm used to create the reference checksum. You cannot take a SHA-256 digest and compare it against an MD5 value.

## 4. Using the checksum Task to Generate Hashes

### 4.1. Creating a Checksum File Next to the Resource

Basic configuration:

~~~xml
<checksum file="build/downloads/tool.zip"
          algorithm="SHA-256"/>
~~~

If `todir` is not specified, the task writes the checksum file next to the resource. For SHA-256, the default extension is generated from the algorithm name. Use `fileext` to specify the exact extension desired:

~~~xml
<checksum file="build/downloads/tool.zip"
          algorithm="SHA-256"
          fileext=".sha256"/>
~~~

This example creates a checksum file beside `tool.zip` named `tool.zip.sha256`. By default, its content contains only the checksum value.

### 4.2. Storing the Checksum in a Property

If you want to use the checksum value inside the buildfile instead of writing it to a file:

~~~xml
<checksum file="build/downloads/tool.zip"
          algorithm="SHA-256"
          property="tool.sha256"/>
~~~

After the task runs, Ant sets the digest value into the `tool.sha256` property. You can print it to the log for inspection:

~~~xml
<echo message="SHA-256: ${tool.sha256}"/>
~~~

This only computes the checksum of the current file. To verify it, compare it against a reference value obtained from a trusted source.

### 4.3. Specifying a Directory for Checksum Files

The `todir` attribute specifies the root directory where checksum files are written:

~~~xml
<checksum file="build/downloads/tool.zip"
          todir="build/checksums"
          algorithm="SHA-256"
          fileext=".sha256"/>
~~~

Ant writes the checksum inside the specified directory. When verifying later, use the same path layout so the task finds the corresponding checksum file.

## 5. Verifying Checksums from Sidecar Files

### 5.1. What Is a Sidecar?

Many repositories publish a separate checksum file alongside each artifact. For example:

~~~text
tool-2.4.1.zip
tool-2.4.1.zip.sha256
~~~

The second file is a sidecar containing the checksum of the first file. Ant can compare the computed checksum against the sidecar's contents using the `verifyproperty` attribute.

Example:

~~~xml
<checksum file="build/downloads/tool-2.4.1.zip"
          algorithm="SHA-256"
          fileext=".sha256"
          verifyproperty="tool.checksum.matches"/>
~~~

The task looks for a checksum file named `tool-2.4.1.zip.sha256`, recomputes the artifact's SHA-256 hash, and sets the `tool.checksum.matches` property to `true` or `false`.

When using `verifyproperty`, the task does not write a new checksum to a file or property. It uses the sidecar file's contents for verification.

By default, the expected checksum format is a raw digest value. If the publisher provides a sidecar in a different format, such as including the filename on the same line, configure `format` or `pattern` to match that format.

### 5.2. Failing the Build on Checksum Mismatch

The checksum task sets the result property to the string true or false. Because a property with value false is still an existing property, do not use `<fail unless="tool.checksum.matches">` to check the result. The if/unless attributes of fail test whether a property is set, not its boolean value.

You can use a condition to set an error flag:

~~~xml
<checksum file="build/downloads/tool.zip"
          algorithm="SHA-256"
          fileext=".sha256"
          verifyproperty="tool.checksum.matches"/>

<condition property="tool.checksum.failed">
    <equals arg1="${tool.checksum.matches}" arg2="false"/>
</condition>

<fail if="tool.checksum.failed"
      message="SHA-256 verification failed for tool.zip"/>
~~~

If the checksum matches, `tool.checksum.failed` is not set and the target continues. If the checksum does not match, the error flag is set and the fail task stops the build.

### 5.3. Sidecars Must Match Name and Algorithm Exactly

If you download artifact `tool.zip` and sidecar `tool.zip.sha256`, the checksum configuration must use `fileext=".sha256"`.

If the local sidecar has a different name, the task will not find the right file. If the algorithm differs, the computed value will not match. Check:

- Artifact filename after download.
- Sidecar filename published by the server.
- Extension specified in `fileext`.
- Checksum algorithm.
- Sidecar content format.

Do not arbitrarily rename sidecars without understanding the repository's naming convention.

## 6. Verifying Against Reference Checksums Stored in Properties

Not all servers provide sidecars in a format that the checksum task can read directly. Another approach is to store reference digests in a properties file managed alongside the build:

**config/checksums.properties**

~~~properties
tool.sha256=0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

The digest above is only an illustrative placeholder; replace it with the real value published by the distributor.

Load the file and verify:

~~~xml
<property file="config/checksums.properties"/>

<checksum file="build/downloads/tool.zip"
          algorithm="SHA-256"
          property="${tool.sha256}"
          verifyproperty="tool.checksum.matches"/>
~~~

In this mode, the `property` attribute of the checksum task takes on a special meaning: when `verifyproperty` is present, the value of `property` is the expected checksum itself, not the name of a property to receive a new checksum.

Therefore, write `property="${tool.sha256}"` to pass the loaded digest value. Do not write `property="tool.sha256"`, because Ant would then compare against the literal string `tool.sha256` rather than the property's value.

Afterward, check the result with condition and fail as shown above.

Using properties is useful when:

- Reference digests are stored in a version-controlled configuration file.
- The project needs to verify multiple artifacts against pinned reference values.
- The repository does not provide sidecars or uses an inconvenient sidecar format.

Update reference checksums at the same time as artifact version changes. If the URL points to a new version while the property still holds the old version's digest, the build will fail as expected.

## 7. Complete Workflow: Downloading an Artifact and Verifying SHA-256

The following example downloads a ZIP file along with its SHA-256 sidecar, then stops the build if the checksum does not match:

~~~xml
<project name="download-verified-artifact" default="download" basedir=".">
    <property name="download.dir" location="build/downloads"/>
    <property name="artifact.name" value="tool-2.4.1.zip"/>
    <property name="artifact.url"
              value="https://downloads.example.org/tools/tool-2.4.1.zip"/>
    <property name="artifact.file"
              location="build/downloads/tool-2.4.1.zip"/>
    <property name="checksum.url"
              value="https://downloads.example.org/tools/tool-2.4.1.zip.sha256"/>

    <target name="download">
        <mkdir dir="${download.dir}"/>

        <get src="${artifact.url}"
             dest="${artifact.file}"
             verbose="true"
             retries="3"
             maxtime="300"
             usetimestamp="true"/>

        <get src="${checksum.url}"
             dest="${artifact.file}.sha256"
             retries="3"
             maxtime="60"
             usetimestamp="true"/>

        <checksum file="${artifact.file}"
                  algorithm="SHA-256"
                  fileext=".sha256"
                  verifyproperty="artifact.checksum.matches"/>

        <condition property="artifact.checksum.failed">
            <equals arg1="${artifact.checksum.matches}" arg2="false"/>
        </condition>

        <fail if="artifact.checksum.failed"
              message="SHA-256 mismatch for ${artifact.name}"/>
    </target>
</project>
~~~

Run the target:

~~~text
ant download
~~~

Execution flow:

1. Create the `build/downloads` directory.
2. Download the artifact to the exact filename.
3. Download the sidecar to `tool-2.4.1.zip.sha256`.
4. Compute SHA-256 of the artifact and compare it with the sidecar.
5. On mismatch, fail stops the build. On match, the target succeeds.

This example assumes the server provides a sidecar containing only a raw digest and that the checksum URL uses the `.zip.sha256` naming convention. If the repository uses a different name or format, adjust the URL, `fileext`, and `format`/`pattern` accordingly.

In this example, `usetimestamp` helps reduce redundant downloads when the HTTP server provides appropriate timestamps. Even so, the checksum is still verified after the get task completes. When changing the artifact version, update both the URL and checksum sidecar together.

## 8. Downloading and Verifying Multiple Libraries

Multiple artifacts can be downloaded from a list of URLs, but corresponding filenames and checksums must be organized clearly. For a few fixed libraries, declaring each download-and-verify pair explicitly is easy to follow:

~~~xml
<target name="download-libraries">
    <mkdir dir="build/downloads"/>

    <get src="https://repo.example.org/lib/core-2.4.jar"
         dest="build/downloads/core-2.4.jar"/>
    <get src="https://repo.example.org/lib/core-2.4.jar.sha256"
         dest="build/downloads/core-2.4.jar.sha256"/>

    <checksum file="build/downloads/core-2.4.jar"
              algorithm="SHA-256"
              fileext=".sha256"
              verifyproperty="core.checksum.matches"/>

    <condition property="core.checksum.failed">
        <equals arg1="${core.checksum.matches}" arg2="false"/>
    </condition>

    <fail if="core.checksum.failed"
          message="Checksum mismatch: core-2.4.jar"/>

    <get src="https://repo.example.org/lib/adapter-2.4.jar"
         dest="build/downloads/adapter-2.4.jar"/>
    <get src="https://repo.example.org/lib/adapter-2.4.jar.sha256"
         dest="build/downloads/adapter-2.4.jar.sha256"/>

    <checksum file="build/downloads/adapter-2.4.jar"
              algorithm="SHA-256"
              fileext=".sha256"
              verifyproperty="adapter.checksum.matches"/>

    <condition property="adapter.checksum.failed">
        <equals arg1="${adapter.checksum.matches}" arg2="false"/>
    </condition>

    <fail if="adapter.checksum.failed"
          message="Checksum mismatch: adapter-2.4.jar"/>
</target>
~~~

When the list grows long, dependencies can be organized into macros or separate targets to reduce repetition. If using a macro, create local properties for the checksum result and error flag so each invocation does not conflict with previously set properties. Standard Ant properties are immutable once set.

Do not reuse a single shared result property across multiple verifications in the same project if you need to distinguish each artifact's result. Use `<local>` inside a macro or assign distinct property names per library.

## 9. Distinguishing Checksums from Digital Signatures and Artifact Provenance

Checksums and digital signatures are often mentioned together, but they serve different purposes.

- **Checksum** confirms whether file contents match an expected digest.
- **Digital signature** helps verify that data was signed by the holder of the corresponding signing key and has not been altered since signing.
- **Provenance metadata** describes which project an artifact belongs to, its version, where it was published, and by what process.

If both the artifact and its checksum are downloaded from the same server or the same unauthenticated channel, an attacker capable of replacing the artifact could also replace the sidecar. In that case, the two files would still match each other's checksum even though the artifact is not the intended release.

For critical libraries, obtain checksums from a trusted release channel or store verified digests in the repository. When publishers provide digital signatures, verify the signatures using appropriate tools and public keys. Checksums do not replace signature verification.

### 9.1. Recording Provenance and Version

For manually downloaded libraries, store clear metadata:

| Field | Example |
|---|---|
| Artifact name | core |
| Version | 2.4.0 |
| Download source | Official release repository URL |
| Local storage file | lib/core-2.4.0.jar |
| Checksum algorithm | SHA-256 |
| Reference digest | Confirmed SHA-256 value |
| Checksum source | Release page or signed metadata |
| License | Reference to artifact's license |

This information helps maintainers trace where a library came from, why that version is used, and how to re-verify it when needed.

Avoid recording only a generic unversioned URL if the server can change the contents at that same address. Version-pinned URLs and checksums stored alongside metadata make builds more reproducible.

## 10. Adding Verified Libraries to the Classpath

After downloading and verifying successfully, libraries can be added to a Path:

~~~xml
<path id="downloaded.libraries">
    <fileset dir="build/downloads">
        <include name="*.jar"/>
    </fileset>
</path>

<target name="compile" depends="download-libraries">
    <mkdir dir="build/classes"/>

    <javac srcdir="src"
           destdir="build/classes"
           classpathref="downloaded.libraries"
           includeantruntime="false"/>
</target>
~~~

The target dependency ensures the download and verification step completes before compilation. If a checksum mismatches, the download-libraries target fails and the dependent compile target will not succeed.

For projects with many dependencies, place them in a well-defined directory or structure. Do not let old JARs from previous runs mix with the new library set without clear management rules.

Another option is to download into a staging directory and copy or move files into the official lib directory only after verification passes. That way, the lib directory contains only verified artifacts.

## 11. Common Issues

| Symptom | Cause | Resolution |
|---|---|---|
| Get reports failure to open URL | Wrong URL, unreachable server, proxy, or DNS error | Check URL, connectivity, and proxy configuration |
| Downloaded file is not in expected location | `dest` value is a directory or filename is incorrect | Specify an explicit destination file path |
| Build continues despite download failure | `ignoreerrors` is enabled | Disable `ignoreerrors` for required dependencies |
| Old file is retained | `skipexisting` or timestamp skipped the download | Check update policy and run checksum verification |
| Checksum task cannot find sidecar | Wrong `fileext` or mismatched sidecar filename | Check actual filename and `fileext` |
| Checksum always fails | Wrong algorithm, wrong artifact version, or incompatible sidecar format | Check SHA-256/SHA-512 and digest contents |
| Checksum property is false but build does not fail | Used `fail unless` which only checks property existence | Use condition equals false then `fail if` |
| Checksum file includes filename on the line | Sidecar format differs from default CHECKSUM | Configure `format` or `pattern` accordingly |
| Build succeeds with unwanted artifact | Checksum and artifact fetched from the same untrusted source | Use a digest from an independent channel or verify signatures |
| Artifact is re-downloaded too frequently | HTTP timestamps mismatch or caching disabled | Check server metadata and `get` options |

### 11.1. Diagnosing Downloads

When Get fails, check:

- Whether the URL has the right artifact name and version.
- Whether the build machine can reach the host and port.
- Whether the HTTPS certificate is trusted by the Java runtime.
- Whether the server requires authentication or custom headers.
- Whether the proxy is configured properly.
- Whether the destination file is writable.
- Whether the `maxtime` limit is too short for the resource size.

You can enable `verbose="true"` to observe progress. When using a proxy, Ant can pick up OS proxy settings via the `-autoproxy` command-line option on supported Java environments; other environments may require the `setproxy` task.

### 11.2. Diagnosing Checksums

If verification fails to match, do not automatically retry infinitely or ignore the error. Check:

1. Whether the downloaded artifact is the expected version.
2. Whether the sidecar belongs to the exact artifact and version.
3. Whether the chosen algorithm matches the one published by the distributor.
4. Whether the sidecar contains a raw digest or includes filenames, whitespace, or another format.
5. Whether an old file with the same name remains from a previous run.
6. Whether the reference checksum in a properties file was updated along with the artifact.

If a checksum fails, treat the artifact as unverified and do not place it on the classpath or into release steps.

## 12. Best Practices

- Use version-pinned URLs; avoid URLs pointing to mutable latest versions.
- Store artifacts in a dedicated managed directory such as `build/downloads` or `lib`.
- Set `retries` and `maxtime` appropriately for the download size.
- Keep `ignoreerrors="false"` for mandatory dependencies.
- Use `usetimestamp` as an HTTP download optimization, not as content verification.
- Use SHA-256 or SHA-512 instead of MD5/SHA-1 when security-meaningful integrity checks are needed.
- Verify checksums after downloading and before using artifacts.
- When sidecars have a specific format, configure format/pattern properly rather than assuming every checksum file contains only a digest.
- Stop the build whenever a checksum mismatches.
- Store reference digests or verify signatures from a trusted source.
- Never commit credentials or access tokens to a buildfile.
- Clearly document names, versions, source URLs, algorithms, and digests for manually managed libraries.
- Download into staging and move to the lib directory after verification if you need to avoid accidentally using incomplete files.
- Keep dependency directories clean and avoid mixing old and new versions.
- Place only verified artifacts onto the classpath.

## 13. Self-Check for Download and Verification Workflows

Before introducing download tasks into the main build, verify:

1. Does the URL point to the exact artifact and a fixed version?
2. Are the destination filename and directory explicit?
3. Is the destination directory created before downloading?
4. Does Get fail the build on download errors?
5. Are the retry count and timeout reasonable?
6. Are timestamp or skipexisting used without verifying content?
7. Does the reference checksum come from a sidecar or a trusted independent source?
8. Is the algorithm SHA-256 or stronger as required?
9. Do the sidecar filename and `fileext` match exactly?
10. Does the sidecar format match the checksum task configuration?
11. Does a `false` result actually cause the build to fail?
12. Are artifacts added to the classpath only after verification succeeds?
13. Are library provenance and versions documented so others can reproduce the build?

When combining `get` with `checksum`, Ant can automatically download libraries and check their contents before use. This workflow is only meaningful when reference digests come from a trusted source, verification failures halt the build, and version metadata is clearly managed.

## References

- [Apache Ant — Get Task](https://ant.apache.org/manual/Tasks/get.html)
- [Apache Ant — Checksum Task](https://ant.apache.org/manual/Tasks/checksum.html)