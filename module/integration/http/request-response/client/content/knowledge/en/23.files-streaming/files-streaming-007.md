# Verifying Checksums on Downloaded Data

A successful HTTP file download does not guarantee that the received data is accurate. The connection may drop mid-transfer, a proxy or cache may serve the wrong content, a resume operation may stitch bytes incorrectly, or the file may be altered after download. To detect such discrepancies, the client must **compute a checksum/digest over the actual received data** and compare it against a trusted expected value.

Checksum verification is not merely calling SHA-256 on a byte array. For large files, it must stream so the entire file is never loaded onto the heap; publish the file only after verification; understand which bytes the digest covers; and distinguish **integrity** (the data was not unintentionally modified) from **authenticity** (the expected value came from a trusted source).

This lesson belongs to the **Files and streaming** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. It guides verifying downloaded data with JDK HttpClient and Spring WebClient using SHA-256, HTTP digest fields, temporary files, resumable downloads, size limits, error handling, and testing.

## 1. Learning Objectives

After this lesson, you can:

1. Explain checksums, hash digests, and the goal of integrity verification.
2. Choose SHA-256 or SHA-512 over legacy hash algorithms for security-sensitive integrity checks.
3. Compute digests in a streaming fashion with bounded memory when downloading large files.
4. Compare digests against a manifest or an appropriately scoped HTTP digest field.
5. Distinguish `Content-Digest`, `Repr-Digest`, `ETag`, `Content-Length`, and `Content-Range`.
6. Handle content encoding, partial responses, and resume without stitching the wrong bytes.
7. Publish a file only after the checksum matches and all data has been completely written.
8. Combine checksums with TLS, digital signatures, access controls, and size limits.
9. Design tests for mismatches, truncation, corruption, cancellation, and retries.

## 2. Checksums, Hashes, and Integrity

A **checksum** is a value computed from data contents to help detect modifications. In applications, a checksum is typically the output of a hash function such as SHA-256:

\[
digest = SHA256(fileBytes)
\]

If even a single bit changes, the resulting digest will with overwhelming probability be completely different. With SHA-256, the output is 256 bits (32 bytes), commonly formatted as 64 hexadecimal characters or 44 padded Base64 characters.

| Concept | Role | Example |
| --- | --- | --- |
| **Checksum** | Reference value to detect data errors | SHA-256 of a downloaded file |
| **Cryptographic hash** | One-way function producing a digest with collision resistance per algorithm security level | SHA-256, SHA-512 |
| **Integrity** | Received data matches the referenced data | Downloaded file has the same digest as the manifest |
| **Authenticity** | Confirms the data source or manifest is trustworthy | Manifest digitally signed by the publisher |
| **Digital signature** | Verifies integrity and signer identity using a public key | Ed25519/RSA signature on the manifest |

**Hashes do not encrypt data.** You cannot recover original content from SHA-256; nor should hashes be used in place of encryption, HMAC, or digital signatures.

### What Can a Checksum Detect?

- A file truncated by a mid-transfer network disconnect.
- Data corrupted in storage or transit.
- A client stitching chunks incorrectly during resume.
- A downloaded file not matching the artifact published in the manifest.
- A cache/proxy serving a different representation from the expected artifact.

### What Does a Checksum Not Prove by Itself?

- That the file came from the right publisher.
- That the content is benign.
- That the file is the right business version if the manifest itself was replaced.
- That the content was durably persisted by the server.
- That a side-effecting request was not already processed by the server.

If an attacker replaces both the file and the checksum over the same untrusted channel, the comparison can still succeed. **The expected value must be authenticated** via TLS with proper hostname verification, a signed manifest, HMAC, or another trusted channel.

## 3. Choosing a Digest Algorithm

For file download checksums, choose a modern cryptographic hash algorithm:

| Algorithm | Digest length | Recommendation |
| --- | ---: | --- |
| **SHA-256** | 256 bits | Strong default choice for most artifacts and file downloads |
| **SHA-512** | 512 bits | Suitable when systems standardize on SHA-512 or need longer digests |
| SHA-384 | 384 bits | Usable for manifest/application contracts when supported by both sides |
| SHA-1 | 160 bits | Do not use for new tamper-resistance requirements |
| MD5 | 128 bits | Do not use for security integrity |

MD5 or CRC32 still appear occasionally in legacy systems to detect accidental bit flips, but are unsuitable against deliberate crafting of colliding contents. When designing new APIs, prefer SHA-256 or an organization-approved algorithm.

For HTTP digest fields under RFC 9530, the client must also verify that the algorithm is registered and supported by the contract. SHA-256 and SHA-512 are initial Active choices; MD5 and SHA-1 are Deprecated. Do not send an arbitrary algorithm token just because the JVM has a matching `MessageDigest`.

### Lengths and Representations

| Representation | SHA-256 | Form example |
| --- | ---: | --- |
| Byte array | 32 bytes | Binary value |
| Hexadecimal | 64 characters | `a1b2...` |
| Base64 | 44 characters usually with trailing `=` | `obI...=` |
| HTTP Structured Field byte sequence | Base64 enclosed in colons | `sha-256=:obI...=:` |

Never compare a Base64 digest to a hex string or strip padding arbitrarily. Normalize according to the exact encoding specified by the contract.

## 4. Which Sources Provide the Expected Digest?

The client needs the **expected digest** before accepting the file. Common sources:

1. **Signed release manifest:** artifact and SHA-256 signed by the publisher with a trusted key.
2. **Authenticated metadata API:** service returns the digest in a response header or metadata over HTTPS with proper hostname verification.
3. **Trusted internal database:** checksum stored alongside the artifact version in a controlled system.
4. **Independent distribution channel:** checksum published over a different authenticated channel than the file download channel.

Do not take a checksum from an arbitrary response and treat it as tamper-proof if that same response could be replaced. TLS protects data in transit to the verified endpoint; digital signatures verify the manifest even when artifacts are distributed via CDNs or mirrors.

### Example Manifest

~~~json
{
  "artifact": "client-sdk-4.2.1.zip",
  "version": "4.2.1",
  "size": 18342011,
  "digest": {
    "algorithm": "sha-256",
    "encoding": "hex",
    "value": "9f86d081884c7d659a2feaa0c55ad015..."
  }
}
~~~

This is an illustrative schema; the abbreviated digest value here is not a complete digest for real downloads. A real manifest must include the full 64 hex characters for SHA-256, exact size, and an appropriate signature/authentication.

### Checking Version and Size Alongside the Checksum

A checksum only confirms that contents match the expected digest. If an artifact matches the checksum of a wrong version or wrong name, the client could still install a valid but incorrect package. Verify together:

- Artifact identifier and version.
- Expected size if available.
- Digest algorithm and digest value.
- Publisher source / manifest signature.
- Platform/architecture if the artifact is environment-specific.

## 5. HTTP Digest Fields: `Content-Digest` and `Repr-Digest`

RFC 9530 defines modern HTTP digest fields:

- **Content-Digest:** digest of the message content in the HTTP message.
- **Repr-Digest:** digest of the selected representation data.

Both fields use **HTTP Structured Fields** syntax. A SHA-256 example looks like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/zip
Content-Digest: sha-256=:47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=:
~~~

The Base64 value here is the example digest of empty content, shown only to illustrate syntax. In a real response, the digest must be computed over the exact byte scope of the message.

RFC 9530 replaces RFC 3230 and obsoletes the legacy `Digest` and `Want-Digest` fields. For new APIs, prefer `Content-Digest`, `Repr-Digest`, `Want-Content-Digest`, and `Want-Repr-Digest` per contract rather than inventing semantics for the old `Digest` field.

### Why Are There Two Fields?

These two fields are not freely interchangeable:

| Field | Scope |
| --- | --- |
| **Content-Digest** | Bytes of the message content in the current response, after HTTP transfer framing has been removed |
| **Repr-Digest** | Entire selected representation data of the resource, even when the response carries only part of the representation |

For a `GET 200` returning the full representation with no method/range transformation, both digests usually share the same input. For `GET 206`, `Content-Digest` is computed over the byte slice in the 206 response, whereas `Repr-Digest` is computed over the entire selected representation. For `HEAD`, the message content is empty so `Content-Digest` is the digest of the empty byte sequence, while `Repr-Digest` can still describe the resource representation.

`Content-Encoding` also affects representation data. If the server returns gzip or Brotli, the body bytes may be encoded bytes. An HTTP client that auto-decompresses before handing the body to the application yields bytes different from the message content used to compute `Content-Digest`. Therefore, you must know whether the transport auto-decompresses and pick the matching digest scope; do not assume all digests are computed over decompressed bytes.

Do not hash HTTP/1.1 chunk framing or HTTP/2 frame headers as if they were file contents. The HTTP client handles framing at the transport layer. Understand content coding and client auto-decompression behavior so the hashed bytes match the field scope.

### Structured Fields Are Not Arbitrary Strings

A value like:

~~~http
Content-Digest: sha-256=:BASE64_DIGEST:
~~~

is a Structured Fields dictionary where the digest is a byte sequence delimited by colons. Multiple algorithms or members may appear; do not split blindly on commas to parse the header. Use an RFC 9651-compliant Structured Fields parser and check that the algorithm is permitted by the application.

### Digests Can Appear in Trailers

Some servers send the digest in a **trailer** after the body finishes transmitting. The client can verify it only after reading the entire body and retrieving the trailers. Support for reading trailers varies across JDK, Apache, OkHttp, and Reactor Netty; check the API of your specific transport and version. If the client cannot access trailers, use a manifest or a digest header sent before the body per contract.

**Do not verify before the stream finishes** if the digest arrives in trailers.

## 6. `Content-Digest` Is Not `ETag`

Commonly confused HTTP metadata:

| Header | Purpose | Is it a cryptographic file checksum? |
| --- | --- | --- |
| **Content-Digest** | Digest of message content | Yes, per declared algorithm |
| **Repr-Digest** | Digest of representation data | Yes, per declared algorithm |
| **ETag** | Validator identifying a representation version | Not necessarily |
| **Last-Modified** | Timestamp when the resource was last modified | No |
| **Content-Length** | Byte count of message content | No |
| **Content-Range** | Describes byte range in a 206 response | No |
| **Accept-Ranges** | Signal that the server supports range requests | No |

An `ETag` may be a hash in some implementations, but HTTP does not require it to be a cryptographic checksum. Multipart uploads, compression, object storage, or custom ETag formulas can cause `ETag` not to equal the file's SHA-256.

### Strong and Weak ETags

~~~http
ETag: "artifact-v17"
~~~

is a strong validator per ETag syntax when lacking a weak prefix. For example:

~~~http
ETag: W/"artifact-v17"
~~~

is a weak validator. A weak ETag indicates semantic equivalence of representations, not byte-for-byte identity. When resuming via `If-Range`, you need a **strong validator** if using an ETag to guard byte concatenation.

**Do not use `ETag` as an expected SHA-256** unless the API contract explicitly specifies the algorithm, encoding, and byte scope used to compute the ETag.

## 7. Streaming Digest Computation Without Loading the Entire File into RAM

For large files, avoid:

~~~java
byte[] all = response.body();
byte[] digest = MessageDigest.getInstance("SHA-256").digest(all);
~~~

For a 2 GB file, this requires a huge allocation and can cause `OutOfMemoryError`. Instead:

1. Read small chunks from the response stream.
2. Write each chunk to a temporary file.
3. Update `MessageDigest` with the exact bytes just read.
4. At EOF, finalize the digest.
5. Compare against the expected digest.
6. Publish the file only after a match.

~~~text
HTTP response stream
        |
        v
  Read 64 KiB chunk
        |
        +------------------+
        |                  |
        v                  v
  MessageDigest.update   Write temp file
        |                  |
        +--------+---------+
                 |
          Read next chunk
                 |
          End of stream?
                 |
                 v
         digest() / compare
                 |
           +-----+-----+
           |           |
         Match       Mismatch
           |           |
           v           v
       Atomic move   Delete temp
           |
           v
      Publish file
~~~

With a 64 KiB buffer, copy memory stays nearly constant regardless of file size. Also cap total bytes so the server cannot send an infinite or oversized payload.

## 8. JDK HttpClient Example: Downloading and Verifying SHA-256 Before Publishing

The example below uses Java 11+ and streams the response into a temporary file in the same directory as the destination file. The expected checksum is supplied from a manifest/trusted channel.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;

public final class VerifiedDownload {
    private VerifiedDownload() {}

    public static Path download(
            HttpClient client,
            URI uri,
            Path destination,
            String expectedSha256Hex,
            long maxBytes)
            throws IOException, InterruptedException {

        if (maxBytes <= 0) {
            throw new IllegalArgumentException("maxBytes must be positive");
        }

        byte[] expected = parseSha256Hex(expectedSha256Hex);
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofMinutes(5))
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Download failed, HTTP " + response.statusCode());
            }

            String contentEncoding = response.headers()
                    .firstValue("Content-Encoding")
                    .orElse("identity");
            if (!"identity".equalsIgnoreCase(contentEncoding)) {
                throw new IOException(
                        "Response has non-identity Content-Encoding");
            }

            long declaredLength = response.headers()
                    .firstValueAsLong("Content-Length")
                    .orElse(-1L);
            if (declaredLength > maxBytes) {
                throw new IOException("Content-Length exceeds limit");
            }

            Path target = destination.toAbsolutePath();
            Path parent = target.getParent();
            if (parent == null) {
                throw new IOException("Destination has no parent directory");
            }
            Files.createDirectories(parent);

            if (Files.exists(target)) {
                throw new IOException(
                        "Destination already exists; use versioned path or locked publish");
            }

            Path temp = Files.createTempFile(parent, ".download-", ".part");
            boolean published = false;
            try {
                MessageDigest digest = sha256();
                long total = 0L;
                byte[] buffer = new byte[64 * 1024];

                try (OutputStream output = Files.newOutputStream(
                        temp,
                        StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING)) {
                    int count;
                    while ((count = body.read(buffer)) != -1) {
                        if (count > maxBytes - total) {
                            throw new IOException("Download exceeds maxBytes");
                        }
                        total += count;
                        digest.update(buffer, 0, count);
                        output.write(buffer, 0, count);
                    }
                }

                if (declaredLength >= 0 && total != declaredLength) {
                    throw new IOException("Actual byte count does not match Content-Length");
                }

                byte[] actual = digest.digest();
                if (!MessageDigest.isEqual(expected, actual)) {
                    throw new IOException("SHA-256 does not match expected digest");
                }

                // Temp and target share a directory to allow atomic rename.
                try {
                    Files.move(temp, target,
                            StandardCopyOption.ATOMIC_MOVE);
                } catch (AtomicMoveNotSupportedException unsupported) {
                    throw new IOException(
                            "Filesystem does not support atomic move", unsupported);
                }

                published = true;
                return target;
            } finally {
                if (!published) {
                    Files.deleteIfExists(temp);
                }
            }
        }
    }

    private static MessageDigest sha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("JVM does not support SHA-256", impossible);
        }
    }

    private static byte[] parseSha256Hex(String hex) {
        if (hex == null || hex.length() != 64) {
            throw new IllegalArgumentException("SHA-256 hex must be 64 characters");
        }
        byte[] result = new byte[32];
        for (int i = 0; i < result.length; i++) {
            int high = hexValue(hex.charAt(i * 2));
            int low = hexValue(hex.charAt(i * 2 + 1));
            if (high < 0 || low < 0) {
                throw new IllegalArgumentException("Invalid SHA-256 hex");
            }
            result[i] = (byte) ((high << 4) | low);
        }
        return result;
    }

    private static int hexValue(char value) {
        if (value >= '0' && value <= '9') return value - '0';
        if (value >= 'a' && value <= 'f') return value - 'a' + 10;
        if (value >= 'A' && value <= 'F') return value - 'A' + 10;
        return -1;
    }
}
~~~

### Key Takeaways from the Example

- **HTTP status:** the example accepts only 200. If using `206 Partial Content`, verify `Content-Range` and separate file-assembly logic.
- **Content-Length:** only an additional check. The client still counts actual bytes because the header may be missing, wrong, or inapplicable.
- **Accept-Encoding: identity:** requests an uncompressed representation; the example also rejects responses with non-identity `Content-Encoding` so hashed bytes match the bytes written to disk.
- **MessageDigest.update:** updates the digest per chunk without holding the whole file in memory.
- **MessageDigest.isEqual:** compares the two digest byte arrays; expected must come from a trusted source.
- **Temporary file:** unverified files never appear under the final destination name.
- **Atomic move:** if the filesystem does not support atomic move, the example fails closed and deletes the temp file. The example requires destination not to exist; if replacing existing artifacts is needed, use versioned paths or publish locking and test the specific filesystem's behavior.
- **Response InputStream:** must be closed even on wrong status, checksum mismatch, or read errors.

**Timeout note:** JDK HttpClient with `BodyHandlers.ofInputStream()` can return `HttpResponse` once headers arrive while the caller is still reading the body. `HttpRequest.timeout` should not be treated as the sole guarantee for the entire `InputStream` read duration. Apply body-read/deadline limits and cancellation suited to your application.

## 9. `Content-Length` and Size Limits

`Content-Length` is the byte count of the message content when the field is present and applies to that response. It does not prove the content is right; it only helps detect certain missing/excess-byte cases.

A safe client must:

1. Check `Content-Length` before downloading if present.
2. Bound the actual bytes read.
3. Stop if `maxBytes` is exceeded even when the server declares a smaller `Content-Length` or omits it.
4. Verify actual bytes after EOF if `Content-Length` is present and the byte scope matches.
5. Verify the checksum only after the stream completes.

Never rely solely on `Content-Length` for disk capacity allocation. The server may omit the header, stream the response, or deliver compressed content that expands far beyond the transfer size.

### Bounding Both File Size and Time

Checksums do not prevent a server from sending a massive file. Combine:

- `maxBytes` per artifact type.
- Read/idle timeout.
- Overall download deadline.
- Concurrent download limit.
- Disk quota and free space checks.
- Stream cancellation on caller cancel or deadline expiry.
- Retry policy capable of resuming from verified bytes if supported by the server.

## 10. `Content-Encoding` and Which Bytes Need to Be Hashed?

An HTTP response may use content coding:

~~~http
HTTP/1.1 200 OK
Content-Type: application/zip
Content-Encoding: gzip
Content-Length: 1048576
~~~

The client library might auto-decompress gzip before passing the body to the application. In that case:

- Bytes read from the API stream may be the **decoded representation**.
- `Content-Length` may describe the encoded bytes in the message content, differing from the decompressed bytes written by the application.
- The digest of the message content and the digest of the representation data can differ per HTTP scope.

**Do not compare a digest of decompressed bytes against a digest computed over gzipped bytes**, or vice versa. Identify the digest contract in use, allowed content codings, and whether your client transport auto-decompresses.

For artifacts that must be stored byte-for-byte as published by the issuer, the simplest approach is usually requesting `Accept-Encoding: identity`, rejecting responses with out-of-contract content codings, and hashing the body bytes written to file. If compression is needed, align strictly on the agreed digest field/manifest scope.

## 11. `Content-Digest` and `Repr-Digest` in the Client

If the server supports RFC 9530, the client may receive:

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Repr-Digest: sha-256=:BASE64_REPRESENTATION_DIGEST:
Content-Digest: sha-256=:BASE64_MESSAGE_CONTENT_DIGEST:
~~~

The client must:

1. Parse the Structured Field per standard.
2. Identify an algorithm supported and permitted by policy.
3. Determine the byte scope corresponding to the field.
4. Read the entire response body and update the digest over the exact byte scope.
5. If the digest is in trailers, fetch trailers after the body completes.
6. Compare the computed digest against the received value.
7. Still use TLS/manifest signatures if source authenticity of the digest must be verified.

### Do Not Write a Custom Parser with `split`

A header can contain multiple dictionary members and byte sequences. Structured Fields have specific quoting, escaping, and parsing rules. Do not split the header by commas and assume the first element is SHA-256. Use a tested RFC 9651-compliant Structured Fields parser or compatible library, and accept only application-allowed algorithms.

### Missing or Invalid Digest Headers

| Case | Action |
| --- | --- |
| Valid header, accepted algorithm | Compute and compare |
| Header lacks any client-supported algorithm | Report unverifiable per contract or use an authenticated manifest |
| Malformed header syntax | Do not ignore and mark file as verified |
| Missing header when contract requires it | Refuse to publish |
| Digest mismatch | Delete temp file, record metric/log, and report integrity failure |
| Digest in trailer when client cannot read trailers | Do not claim verified; use another mechanism or fail |

If checksums are optional, the application may download the file yet must represent it as **UNVERIFIED** and forbid using it for tasks requiring mandatory integrity.

## 12. Resumable Downloads and Whole-File Checksums

For large files, restarting from zero after a disconnect is costly. HTTP `Range` lets you request part of a representation:

~~~http
GET /artifacts/big-file.tar HTTP/1.1
Range: bytes=1048576-
If-Range: "release-42"
~~~

The server may return:

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 1048576-2097151/8388608
Content-Length: 1048576
ETag: "release-42"
~~~

The client must verify:

- Status is **206 Partial Content** for a range response.
- `Content-Range` starts at the exact offset needed to append.
- Total representation size matches the confirmed metadata.
- Strong ETag/`If-Range` or appropriate validator guarantees the segments belong to the same representation.
- Received byte range length matches `Content-Range`/`Content-Length` where applicable.
- Never append a `200` response to a partial file as if it were the continuation.

### When the Server Returns 200 Instead of 206

If `Range` is unsupported or the validator no longer matches, the server can return the entire representation with `200`. The client must treat it as a fresh download, truncating the partial file or creating a new temporary file; never append a full response onto existing partial bytes.

### Verifying Checksums After Resuming

A safe and straightforward approach:

1. Resume chunks into the temporary file at exact offsets.
2. Verify each range response and validator.
3. Once the full file is present, sequentially read the temporary file to compute the whole-file SHA-256, or maintain safely recoverable digest state.
4. Compare against the expected digest of the **entire artifact**.
5. Publish only after the whole-file digest matches.

Never concatenate per-chunk SHA-256 digests and treat the result as the whole-file SHA-256:

\[
SHA256(chunk_1 \parallel chunk_2)
\neq
SHA256(SHA256(chunk_1) \parallel SHA256(chunk_2))
\]

Those are two different computations. If per-chunk independent verification is needed, use a manifest with chunk hashes or a Merkle tree under a well-defined protocol.

## 13. Merkle Trees and Per-Chunk Verification

For very large artifacts or parallel downloads, a manifest can provide per-chunk hashes. A Merkle-tree design computes leaf hashes and combines them into a root hash:

~~~text
              Root hash
              /       \
          Hash AB     Hash CD
          /   \       /   \
       Hash A Hash B Hash C Hash D
         |      |      |      |
       Chunk A Chunk B Chunk C Chunk D
~~~

Clients can verify each chunk against authenticated hashes or verify inclusion proofs against a trusted root hash. Benefits:

- Detect corrupted chunks immediately while downloading.
- Download in parallel and retry individual chunks.
- Avoid re-reading the entire file to locate bad chunks when manifests/proofs are authenticated.
- Support chunk caching and distributed downloads.

However, a Merkle tree requires **exact definitions** of chunk size, ordering, length encoding, domain separation, and hash algorithm. Never combine digests ad hoc. The root hash must come from a trusted manifest or channel.

## 14. Spring WebClient: Streaming `DataBuffer`s and Updating the Digest

For large files, avoid `bodyToMono(byte[].class)` because it can buffer the entire body in memory. `WebClient` lets you receive individual `DataBuffer`s and process them as a stream.

The example below illustrates the core pipeline: updating the digest over a duplicated `ByteBuffer` view before the buffer is written, writing buffers to a temporary file, releasing buffers after writing, and verifying the digest. Verify `DataBufferUtils` APIs and resource behavior against your project's Spring Framework version.

~~~java
import java.nio.ByteBuffer;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public Mono<Path> downloadVerified(
        WebClient client,
        String uri,
        Path tempFile,
        byte[] expectedDigest) {

    return client.get()
            .uri(uri)
            .exchangeToMono(response -> {
                if (!response.statusCode().is2xxSuccessful()) {
                    return response.releaseBody()
                            .then(Mono.error(new IllegalStateException(
                                    "HTTP " + response.statusCode().value())));
                }

                return Mono.fromCallable(
                                () -> MessageDigest.getInstance("SHA-256"))
                        .flatMap(digest -> {
                            Flux<DataBuffer> hashed =
                                    response.bodyToFlux(DataBuffer.class)
                                            .doOnNext(buffer -> {
                                                ByteBuffer view = buffer
                                                        .asByteBuffer()
                                                        .duplicate();
                                                digest.update(view);
                                            });

                            return DataBufferUtils.write(
                                            hashed,
                                            tempFile,
                                            StandardOpenOption.WRITE,
                                            StandardOpenOption.TRUNCATE_EXISTING)
                                    .then(Mono.fromCallable(() -> {
                                        byte[] actual = digest.digest();
                                        if (!MessageDigest.isEqual(
                                                expectedDigest, actual)) {
                                            throw new IllegalStateException(
                                                    "SHA-256 mismatch");
                                        }
                                        return tempFile;
                                    }));
                        });
            });
}
~~~

This is an **illustrative streaming/digest pipeline**, not a complete production downloader. The `Path` overload of `DataBufferUtils.write` returns `Mono<Void>`, manages `AsynchronousFileChannel`, and releases written `DataBuffer`s; do not add a second release. With overloads accepting a channel or `OutputStream` directly, the application must manage channel/stream lifecycle and buffer releases itself. When integrating:

- Create the temp file before subscribing, on the same filesystem as the destination.
- Handle temp file cleanup on error, timeout, or cancellation.
- Enforce `maxBytes` in the stream before writing past the limit.
- Ensure the write API has completed and the file is closed before computing/comparing the digest.
- Release every `DataBuffer` exactly once; also handle buffers discarded on cancellation/error per your Spring version's contract.
- Run blocking filesystem operations on an appropriate scheduler, never blocking the event loop.
- Perform the atomic move as the final step after the digest matches.
- Reconcile status 206/`Content-Range` separately for range downloads.

In real applications, encapsulate these steps into a component with a tested lifecycle rather than copying short snippets into controllers.

## 15. Why Write to a Temporary File?

If you write directly to the destination file and the final checksum mismatches, another consumer may have already read the corrupted file. Safe approach:

1. Write to a temporary file in the same directory or on the same filesystem.
2. Flush/close output and finalize the digest.
3. Verify expected digest, expected size, and metadata.
4. Atomically move to the final filename.
5. If any step fails, delete the temporary file.

~~~text
destination.bin (currently active version)

New download
     |
     v
.download-123.part
     |
     v
SHA-256 match?
   /       \
 No         Yes
 |           |
 v           v
Delete     Atomic move
temp       to destination.bin
              |
              v
         New file visible
~~~

### Atomic Move and Filesystems

Atomic move is generally guaranteed only when source and destination reside on a filesystem supporting that operation, typically the same filesystem. Creating the temp file in the destination directory improves the chance of atomic rename. When the destination already exists, replacement behavior with `ATOMIC_MOVE` depends on the filesystem/provider; do not rely on `REPLACE_EXISTING` to assume every platform replaces atomically in the same way.

If the filesystem does not support atomic move, decide based on product requirements:

- **Atomic publish required:** fail and preserve the existing destination file.
- **Non-atomic publish acceptable:** use a regular move, while protecting consumers from reading a file mid-replacement.

Never silently fall back to writing directly to the destination file when atomic move fails.

### Durability Differs from Integrity

A matching checksum does not guarantee data will survive a power loss. When high durability is needed, consider flushing/syncing the file and directory per OS/filesystem before publishing. This is separate from integrity; not every download application needs `fsync`.

## 16. Download Cancellation, Retries, and Resources

When the caller cancels or the deadline expires:

- Stop reading the response stream.
- Cancel the HTTP exchange as supported by the client.
- Close the body stream or release `DataBuffer`s.
- Close the file channel/output.
- Delete the unverified temporary file.
- Do not publish the file.
- Do not let background retries continue once the workflow is cancelled.

When retrying:

- File download `GET`s can generally be replayed, using proper validators/ranges.
- If restarting from scratch, create a new temp file or truncate in a controlled way.
- If resuming, verify `ETag`/`If-Range` and `Content-Range` before appending.
- Never retry checksum mismatches indefinitely; a mismatch may indicate a broken source, cache, or manifest.
- Bound attempts, backoff, and total deadline.

**Never retry a POST upload merely because of a response checksum mismatch** if the server may already have saved the object. Upload retries require an idempotency key, upload session ID, or reconciliation mechanism.

## 17. Verifying Checksums from an Already-Downloaded File

If a file already exists on disk, you can compute its digest via streaming:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class FileChecksum {
    private FileChecksum() {}

    public static String sha256(Path file) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream input = Files.newInputStream(file)) {
                byte[] buffer = new byte[64 * 1024];
                int count;
                while ((count = input.read(buffer)) != -1) {
                    digest.update(buffer, 0, count);
                }
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException("SHA-256 unavailable", impossible);
        }
    }
}
~~~

This example uses `HexFormat`, which requires **Java 17+**. If a module runs Java 11, use a byte-array-to-hex helper like the digest parser in section 8, or upgrade the runtime per project policy.

Independent verification command:

~~~bash
sha256sum downloaded-artifact.zip
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash -LiteralPath .\downloaded-artifact.zip -Algorithm SHA256
~~~

Compare the output against the digest from a trusted manifest. A local hash command only computes the value; it does not authenticate the manifest or publisher.

## 18. Testing Integrity

Test content, transport, file lifecycle, and the expected digest source:

| Scenario | Simulation | Expectation |
| --- | --- | --- |
| Valid file | Server returns exact bytes and matching manifest SHA-256 | File is published |
| Single byte altered | Server returns body differing from manifest | Mismatch, temp deleted |
| Truncated body | Server closes socket early | Not published; read error or length mismatch |
| Wrong `Content-Length` | Header smaller/larger than actual bytes | Stop or report mismatch |
| Missing `Content-Length` | Chunked/HTTP2 stream | Count actual bytes and enforce `maxBytes` |
| File exceeds `maxBytes` | Server streams past limit | Cancel/stop, delete temp |
| Malformed digest header | `Content-Digest` violates Structured Field syntax | Do not mark verified |
| Unsupported algorithm | Server sends only an unallowed digest algorithm | Fail per policy |
| `Content-Encoding: gzip` | Client auto-decompresses | Hash the agreed byte scope |
| Valid Range | Server returns 206 with exact `Content-Range` | Append at exact offset |
| Wrong Range offset | `Content-Range` starts at different offset than requested | Reject chunk |
| `If-Range` mismatch | Server returns 200 new representation | Restart from scratch, do not append |
| Weak ETag | Resume uses weak validator | Do not use for byte identity |
| Trailer digest | Digest arrives only after body | Verify after reading full body and trailers |
| Cancellation | Caller cancels mid-body | Close stream, delete temp, do not publish |
| Disk full | File write fails | Do not publish; clean up temp if possible |
| Atomic move unsupported | Test filesystem lacks support | Fail per policy, existing target preserved |
| Tampered manifest | Both file and digest modified | Manifest signature check must catch it |
| Matching digest, wrong version | Different artifact with valid digest | Version/identifier check must reject |

### Testing Edge Cases

- Empty file: SHA-256 has a deterministic non-null value.
- File exactly equal to `maxBytes`: accepted if other conditions pass.
- File exceeding `maxBytes` by one byte: rejected.
- Uppercase/lowercase expected digest: hex parser should accept both if permitted by contract.
- Expected digest with wrong length or non-hex characters: reject before starting the download.
- Two downloads targeting the same destination: require locking, versioned temp files, or publish protection against mutual overwrites.
- Destination already exists: replace only after the new file is verified.

## 19. Observability and Diagnostics

Useful logs/metrics:

- Normalized artifact identifier/version.
- Digest algorithm and status (`VERIFIED`, `MISMATCH`, `UNVERIFIED`).
- Expected size and actual bytes.
- Download duration, throughput, and retry count.
- HTTP status, content coding, and range offset.
- Digest source: signed manifest, authenticated metadata, or HTTP field.
- Failure reason: truncated, malformed digest, unsupported algorithm, mismatch, max size, disk error.
- Temporary-file cleanup outcome.

Never log entire files, private tokens, signed URLs, or manifests containing secrets. For sensitive files, avoid logging even the digest if the digest itself could serve as a searchable identifier; log artifact ID and verification status.

### Alerts Should Distinguish Network Errors from Integrity Errors

| Rising metric | Likely area to investigate |
| --- | --- |
| Truncation / connection reset | Network, proxy, timeouts, upstream stream |
| Digest mismatch | Cache/CDN, artifact publication, corruption, manifest/version mismatch |
| Unsupported digest algorithm | Contract changed or client outdated |
| Max-size rejection | Wrong manifest/metadata or endpoint returning unexpected data |
| Disk write failure | Disk space, file permissions, filesystem |
| Resume mismatch | ETag/`If-Range`/`Content-Range` and representation versions |

Do not auto-retry indefinitely on digest mismatch. Retain enough logs to reconcile source and artifact version without storing sensitive contents.

## 20. Common Mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Hashing whole body into `byte[]` | Exhausts heap on large files | Stream-hash chunk by chunk |
| Trusting `Content-Length` as checksum | Only a size, does not verify bytes | Compare digests |
| Treating `ETag` as SHA-256 | ETag is not required to be a hash | Use explicit digest field/manifest algorithm |
| Fetching expected digest from same untrusted source | Attacker can replace both file and digest | TLS to verified endpoint, signed manifest, or separate channel |
| Writing directly to destination file | Consumers can read unverified files | Temp file and atomic publish |
| Comparing hex to Base64 | Different encodings | Parse to byte arrays before comparing |
| Comparing decompressed bytes to compressed digest | Wrong digest scope | Align content coding and digest scope |
| Appending chunks without checking `Content-Range` | Can stitch wrong representation | Range validation and strong validator |
| Concatenating chunk hashes as whole-file SHA-256 | Result is not SHA-256 of concatenated file | Hash whole file or use a Merkle protocol |
| Ignoring trailer digests | Can miss the final verification value | Read trailers after body completes |
| Ignoring `DataBuffer` releases | Leaks buffers / direct memory | Release per lifecycle |
| Retrying checksum mismatches infinitely | Amplifies source or manifest errors | Cap attempts, investigate mismatch |
| Omitting `maxBytes` limit | Risk of disk exhaustion | Check header and enforce actual bytes |
| Modifying file after verification | Checksum no longer describes published file | Never mutate post-verify; enforce permissions and lifecycle |

## 21. Production Checklist

- [ ] Expected digest comes from an authenticated manifest/channel.
- [ ] Algorithm is allowlisted; prefer SHA-256 or SHA-512.
- [ ] Digest encoding and byte scope are explicitly defined.
- [ ] `Content-Digest`/`Repr-Digest` are not confused with `ETag` or `Content-Length`.
- [ ] `Content-Encoding` and auto-decompression are controlled.
- [ ] Large files are streamed with bounded buffers.
- [ ] `maxBytes`, deadline, idle timeout, and disk quota are enforced.
- [ ] Actual bytes are counted; `Content-Length` is only a supplementary check.
- [ ] Response streams, file streams, and `DataBuffer`s are closed/released.
- [ ] Files are written to a temp path and published only after digest match.
- [ ] Atomic move or non-atomic policy is explicitly decided.
- [ ] Range resume verifies 206, `Content-Range`, and strong validators.
- [ ] Whole-file digest is verified after resume completes.
- [ ] Cancellation/error cleans up temp and does not publish.
- [ ] Tests cover mismatch, truncation, malformed headers, content encoding, ranges, and disk failure.
- [ ] Metrics distinguish network failures, integrity failures, and storage failures.

## 22. Self-Check Questions

1. How does a checksum differ from a digital signature?
2. Why is SHA-256 preferred over MD5 for tamper-resistant integrity?
3. If both a file and its checksum are downloaded from an unauthenticated source, does the checksum stop an attacker?
4. How do the scopes of `Content-Digest` and `Repr-Digest` differ?
5. Why is `ETag` not automatically the file's SHA-256?
6. What errors can `Content-Length` catch, and what does it not prove?
7. Why must large files be hashed via streaming?
8. Why should unverified files be written to a temporary file?
9. What scenario does atomic move protect consumers from?
10. When a client auto-decompresses gzip, which bytes can differ from the hashed bytes?
11. During resume, why are strong ETag/`If-Range` and `Content-Range` checks necessary?
12. Why can't you concatenate per-chunk digests to obtain the whole-file SHA-256?
13. When can a digest in a trailer be verified?
14. When WebClient processes `DataBuffer`s, why must releases be managed?
15. On checksum mismatch, should you retry indefinitely?

**Suggested answers:** (1) Checksums detect contents differing from expected; signatures authenticate the signer and the integrity of signed data. (2) MD5 has practical collision attacks; SHA-256 is a safer choice. (3) No. (4) Message content vs. representation data. (5) ETag is a validator whose generation is not required to be a hash. (6) Can catch missing/excess bytes; does not confirm right contents. (7) Keeps memory usage nearly constant. (8) Prevents consumers from seeing unverified files. (9) Prevents exposing partial files during replacement. (10) Content-coded message bytes differ from decompressed representation bytes. (11) To ensure ranges belong to the same representation and exact offset. (12) The hash of concatenated hashes is a different calculation. (13) After the body completes and the client retrieves the trailers. (14) `DataBuffer` may use pooled/direct memory requiring lifecycle release. (15) No; cap retries and investigate source, version, and manifest.

## References

- [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): `Content-Digest` and `Repr-Digest` in HTTP.
- [RFC 9651 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc9651): syntax and parsing of Structured Fields.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): representations, content coding, ETag, `Content-Range`, and range requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): validators and cache behavior.
- [Java MessageDigest API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html): computing and comparing digests.
- [JDK HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): response body handlers and HTTP client.
- [Spring Framework DataBufferUtils](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): writing, releasing, and managing `DataBuffer`s.

**Key takeaway:** Mark a file **VERIFIED** only after reading the entire matching byte scope, computing the digest with an approved algorithm, and comparing it against a trusted expected value. For large files, stream-hash into a temporary file, check size/metadata, and only then publish. Checksums protect integrity; TLS and digital signatures protect trust in the data source.
