# Verifying Direct Output, File Redirection, and Piping on Windows or Linux

## 1. Objective: Pinpointing Which Boundary Alters Bytes

In the **JAVA_VERSION_JAVA18** module, UTF-8 becomes the default charset for many Java APIs starting in JDK 18 under [JEP 400](https://openjdk.org/jeps/400). This makes default behavior more consistent, yet a Java program still interacts with terminals, files, shells, and other processes. Each boundary can have its own byte-handling rules.

This lesson belongs to the **Encoding Verification** chapter. We will trace the same string across three paths:

1. **Direct output:** Java writes to the terminal attached to the process. The terminal must decode bytes and the font must render glyphs.
2. **File redirection:** the shell captures Java's stdout bytes and writes them to a file. Actual bytes can be inspected with a hex viewer without trusting visual rendering.
3. **Piping:** the stdout of the first Java process becomes the stdin of a second process. We will use a receiver program that reads raw bytes, prints hex, and attempts strict UTF-8 decoding.

We will compare two ways of emitting data:

- `System.out.print(String)` so `PrintStream` encodes the String using the stream's own charset.
- `System.out.write(byte[])` with bytes explicitly encoded as UTF-8, bypassing `PrintStream`'s String-to-byte conversion.

**Diagnostic principle:** `Charset.defaultCharset()` reveals the JVM's default charset; `System.out.charset()` reveals the charset `PrintStream` uses to encode characters; and the terminal, shell, or receiving process decides how to interpret those bytes next. You cannot infer the entire path from just one of these values.

## 2. Three Paths of stdout

```text
                       +------------------------+
                       | Java String in JVM     |
                       +------------+-----------+
                                    |
                   +----------------+----------------+
                   |                                 |
          System.out.print(text)           getBytes(UTF_8)
                   |                                 |
           PrintStream charset             explicit UTF-8 bytes
                   |                                 |
                   +----------------+----------------+
                                    |
                               stdout bytes
                                    |
                +-------------------+-------------------+
                |                   |                   |
             Terminal          Redirect file       Native pipe
                |                   |                   |
          decode + font          raw bytes          stdin bytes
                |                   |                   |
          visual display         hex viewer       consumer check
```

All three paths can produce different outcomes even from a single source string:

- The terminal may misrender because of its decoding charset or font.
- A redirected file may hold non-UTF-8 bytes if `PrintStream` emits using a different charset.
- A pipe between two native processes normally passes bytes directly, yet a shell may decode and re-encode when executing pipelines under its own object model.

## 3. Information to Record Before Testing

On JDK 18+, `PrintStream.charset()` is a public API to inspect the charset used by a `PrintStream`. Check stdout and stderr separately because they are independent streams. If the JVM has a `Console`, `Console.charset()` reports the console's charset; `System.console()` may return `null` when running in an IDE, service, or pipe.

| Information | API / command | What it tells you |
| --- | --- | --- |
| JVM default charset | `Charset.defaultCharset()` | Charset used by default-reliant APIs. JDK 18+ defaults to UTF-8 per JEP 400, unless configured with a supported compatibility setting. |
| stdout charset | `System.out.charset()` | Charset `PrintStream` uses when writing characters to stdout. |
| stderr charset | `System.err.charset()` | Charset `PrintStream` uses when writing characters to stderr. |
| Console charset | `System.console().charset()` if Console exists | Console charset detected by the JVM. |
| Windows console code page | `chcp` in Command Prompt | Active code page in the console host. |
| Linux locale charset | `locale charmap` | Charset of the current locale in the process environment. |

These details are per-layer evidence. `System.out.charset()` does not tell you whether a font has glyphs; `chcp` does not prove file bytes were encoded properly; `locale charmap` does not confirm the contents of a specific file.

## 4. Program Testing stdout in Four Modes

Save the code below as **StdoutTransportProbe.java** in UTF-8. The program has five modes:

- `--info`: prints charset details in ASCII.
- `--text`: writes the string via `System.out.print`, using `PrintStream`'s charset.
- `--raw-utf8`: writes explicitly encoded UTF-8 bytes.
- `--stderr-text`: writes the string via `System.err.print`, using stderr's charset.
- `--capture`: reads all of stdin as bytes, prints length and hex, compares against expected UTF-8 bytes, and attempts strict decoding.

Capture mode emits only an ASCII report using `System.out.write`, ensuring consumer output is not affected by encoding another Vietnamese string.

```java
import java.io.Console;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.Locale;

public final class StdoutTransportProbe {
    private static final String SAMPLE =
            "ASCII|Tiếng Việt|café|€|🚀\n";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Use --info, --text, --raw-utf8, --stderr-text or --capture");
        }

        switch (args[0]) {
            case "--info" -> printInfo();
            case "--text" -> writeText();
            case "--raw-utf8" -> writeRawUtf8();
            case "--stderr-text" -> writeStderrText();
            case "--capture" -> capture();
            default -> throw new IllegalArgumentException("Unknown mode");
        }
    }

    private static void printInfo() throws IOException {
        Console console = System.console();

        writeAsciiLine("DEFAULT_CHARSET="
                + java.nio.charset.Charset.defaultCharset().name());
        writeAsciiLine("STDOUT_CHARSET=" + System.out.charset().name());
        writeAsciiLine("STDERR_CHARSET=" + System.err.charset().name());
        writeAsciiLine("CONSOLE_CHARSET="
                + (console == null ? "<no-console>" : console.charset().name()));
        writeAsciiLine("FILE_ENCODING="
                + System.getProperty("file.encoding"));
        writeAsciiLine("NATIVE_ENCODING="
                + System.getProperty("native.encoding"));
    }

    private static void writeText() {
        // PrintStream converts String to bytes using the stream's charset.
        System.out.print(SAMPLE);
        System.out.flush();
    }

    private static void writeRawUtf8() throws IOException {
        // Bytes already explicitly encoded; write(byte[]) does not encode a String.
        byte[] bytes = SAMPLE.getBytes(StandardCharsets.UTF_8);
        System.out.write(bytes);
        System.out.flush();
    }

    private static void writeStderrText() {
        // Separately check the charset of stderr PrintStream.
        System.err.print(SAMPLE);
        System.err.flush();
    }

    private static void capture() throws IOException {
        // Read raw bytes from stdin without using a Reader or default charset.
        byte[] received = System.in.readAllBytes();
        byte[] expected = SAMPLE.getBytes(StandardCharsets.UTF_8);

        writeAsciiLine("BYTE_LENGTH=" + received.length);
        writeAsciiLine("HEX="
                + HexFormat.ofDelimiter(" ").withUpperCase()
                        .formatHex(received));
        writeAsciiLine("MATCH_EXPECTED_UTF8="
                + Arrays.equals(received, expected));

        try {
            String decoded = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(received))
                    .toString();

            writeAsciiLine("UTF8_DECODE=PASS");
            writeAsciiLine("CODE_POINTS=" + codePoints(decoded));
        } catch (CharacterCodingException malformed) {
            writeAsciiLine("UTF8_DECODE=REJECTED");
            writeAsciiLine("ERROR=" + malformed.getClass().getSimpleName());
        }
    }

    private static String codePoints(String value) {
        StringBuilder result = new StringBuilder();
        value.codePoints().forEach(cp -> {
            if (result.length() > 0) result.append(' ');
            result.append(String.format(Locale.ROOT, "U+%04X", cp));
        });
        return result.toString();
    }

    private static void writeAsciiLine(String value) throws IOException {
        System.out.write(value.getBytes(StandardCharsets.US_ASCII));
        System.out.write('\n');
        System.out.flush();
    }
}
```

Compile on JDK 18 or newer:

```bash
javac -encoding UTF-8 StdoutTransportProbe.java
```

`-encoding UTF-8` specifies the source file's charset during compilation. This separates source encoding issues from runtime stdout issues.

## 5. Checking Direct Output on the Terminal

First, inspect the charsets used by the JVM and streams:

```bash
java StdoutTransportProbe --info
```

Next, write the sample string directly to the terminal:

```bash
java StdoutTransportProbe --text
```

Compare with direct UTF-8 byte output mode:

```bash
java StdoutTransportProbe --raw-utf8
```

Observations:

- If `--text` and `--raw-utf8` render identically, that is a good sign, though it does not yet prove the font can draw every character.
- If the two modes render differently, compare `STDOUT_CHARSET`, the console charset, and the terminal's code page/locale.
- If accented characters render improperly while redirected bytes are valid UTF-8, the problem likely lies in the consumer or font.
- If `--text` bytes do not match expected UTF-8 while `--raw-utf8` does, `PrintStream` is encoding in a non-UTF-8 charset or an intermediate layer is converting it.

On Windows, you can check the Command Prompt code page:

```cmd
chcp
```

On Linux, check the locale:

```bash
locale
locale charmap
```

Do not change the code page or locale before recording initial results. When diagnosing, preserve the observed configuration and bytes for comparison.

## 6. Redirecting stdout to a File and Inspecting Actual Bytes

### 6.1. Linux

Redirect `--text` and `--raw-utf8` modes into two separate files:

```bash
java StdoutTransportProbe --text > stdout-text.bin
java StdoutTransportProbe --raw-utf8 > stdout-raw-utf8.bin

xxd -g 1 stdout-text.bin
xxd -g 1 stdout-raw-utf8.bin
```

Or use:

```bash
od -An -tx1 -c stdout-text.bin
od -An -tx1 -c stdout-raw-utf8.bin
```

Expected UTF-8 bytes of the sample string begin as follows:

```text
ASCII|Tiếng Việt|café|€|🚀
41 53 43 49 49 7c 54 69 e1 ba bf 6e 67 20 56 69 e1 bb 87 74 ...
```

Use `xxd` or `od` to inspect bytes; do not rely on the hex viewer's right-hand character column if the terminal itself may misrender.

### 6.2. Windows Command Prompt

In `cmd.exe`, redirect stdout of a native process directly to a file:

```cmd
java StdoutTransportProbe --text > stdout-text.bin
java StdoutTransportProbe --raw-utf8 > stdout-raw-utf8.bin
```

`cmd.exe` writes stdout bytes into the file. To inspect bytes, use `Format-Hex` or a hex viewer. Do not use `type`, `Get-Content`, or a text editor as proof of raw bytes, because text-display tools must decode bytes according to some rule.

Run the following commands in PowerShell to inspect the bytes of both files:

```powershell
Format-Hex -Path .\stdout-text.bin
Format-Hex -Path .\stdout-raw-utf8.bin
```

### 6.3. PowerShell and Version Differences

PowerShell models native command handling differently from POSIX shells and `cmd.exe`:

- Windows PowerShell 5.1 processes many redirection/pipeline operations using a text model; the `>` operator is not a reliable choice for saving raw stdout bytes of a native process.
- PowerShell 7.4 and newer preserve byte streams when redirecting native command output to files and piping native commands to native commands.
- If the PowerShell version is unknown or consistent byte measurement is needed, use `cmd.exe /d /c` for native redirection/pipelines, or run in an appropriate shell.

Example invoking `cmd.exe` from PowerShell:

```powershell
cmd.exe /d /c "java StdoutTransportProbe --raw-utf8 > stdout-raw-utf8.bin"
Format-Hex -Path .\stdout-raw-utf8.bin
```

Do not confuse `Format-Hex` with `Get-Content`: `Format-Hex` reads and displays bytes; `Get-Content` reads content according to text rules.

## 7. Testing Pipes Between Two Java Processes

Piping is a way to verify bytes across a process boundary. The first process writes only the payload; the second reads `System.in` using `readAllBytes()` and prints hex bytes.

### 7.1. Linux or macOS

Run both modes:

```bash
java StdoutTransportProbe --text | java StdoutTransportProbe --capture
java StdoutTransportProbe --raw-utf8 | java StdoutTransportProbe --capture
```

The line `MATCH_EXPECTED_UTF8=true` confirms that the received bytes match the sample string's expected UTF-8 bytes identically. `UTF8_DECODE=PASS` confirms only that the bytes decode as valid UTF-8; bytes could still be valid yet hold different content, so always verify `MATCH_EXPECTED_UTF8` as well.

When using Bash and wanting to catch failures in either producer or consumer, enable `pipefail` before running the pipeline:

```bash
set -o pipefail
java StdoutTransportProbe --raw-utf8 | java StdoutTransportProbe --capture
```

### 7.2. Windows Command Prompt

Use `cmd.exe`'s native pipe:

```cmd
java StdoutTransportProbe --text | java StdoutTransportProbe --capture
java StdoutTransportProbe --raw-utf8 | java StdoutTransportProbe --capture
```

When running from PowerShell, invoke `cmd.exe` so the entire pipe is handled by Command Prompt:

```powershell
cmd.exe /d /c "java StdoutTransportProbe --raw-utf8 | java StdoutTransportProbe --capture"
```

With PowerShell 7.4+, native-to-native pipelines preserve byte streams. In older versions, native output may be decoded into PowerShell strings and re-encoded when passed to the next command. That can alter bytes and stop the test from measuring Java stdout in isolation.

### 7.3. Interpreting Pipe Results

| Result | Meaning |
| --- | --- |
| `MATCH_EXPECTED_UTF8=true`, `UTF8_DECODE=PASS` | Bytes reached the consumer identically to the sample UTF-8 payload. |
| `MATCH_EXPECTED_UTF8=false`, `UTF8_DECODE=PASS` | Bytes are still valid UTF-8, yet content/encoding differs from expected. |
| `UTF8_DECODE=REJECTED` | Received bytes contain a sequence invalid under UTF-8. |
| `--raw-utf8` passes, `--text` fails | Inspect `PrintStream`'s charset and how the shell forwards native bytes. |
| Both fail | Inspect source, executable, intermediate shell, or consumer; do not blame the font based on a pipe test. |

## 8. Separating stdout, stderr, and Conversion Layers

`System.out` and `System.err` are two separate `PrintStream` instances and may have separate charsets. When inspecting stdout bytes, do not merge stderr into stdout via `2>&1`, because error messages or warnings can interleave into the payload. If stderr needs testing, redirect it separately:

```bash
java StdoutTransportProbe --stderr-text 2> stderr-text.bin
```

In `cmd.exe`:

```cmd
java StdoutTransportProbe --stderr-text 2> stderr-text.bin
```

In PowerShell, inspect the file's bytes with `Format-Hex -Path .\stderr-text.bin`.

Several other layers can also affect data:

- **Terminal emulator:** decodes bytes and renders characters.
- **Shell:** may forward bytes verbatim or decode and recreate strings, depending on shell type, version, and pipeline type.
- **IDE/test runner:** may capture stdout through its own console layer.
- **SSH/container/log collector:** may have its own decoder, transport, or formatter.
- **Fonts and text shaping:** determine whether glyphs draw properly after characters are decoded.

If both redirected files and pipes carry exact bytes while the terminal renders improperly, inspect the terminal decoder and font. If the file already holds wrong bytes, inspect `PrintStream`'s charset or payload creation before adjusting the terminal.

## 9. Evidence-Based Diagnostic Procedure

1. **Record JVM and stream charsets:** run `--info` and save `DEFAULT_CHARSET`, `STDOUT_CHARSET`, `STDERR_CHARSET`, and `CONSOLE_CHARSET`.
2. **Test direct output:** compare `--text` and `--raw-utf8`; note which glyphs are wrong.
3. **Redirect to files:** create two separate files and inspect bytes with `Format-Hex`, `xxd`, or `od`.
4. **Pipe across processes:** use `--capture` to read bytes at the receiver, verifying hex, strict UTF-8 decoding, and comparison with the canonical payload.
5. **Identify the shell:** on Windows check whether you are using CMD, Windows PowerShell 5.1, or PowerShell 7.4+; on Linux check shell and locale.
6. **Separate stderr:** do not mix error logs into payloads when exact byte verification is needed.
7. **Check fonts last:** if code points and bytes are both right yet glyphs render wrong, inspect font fallback and combining mark/emoji shaping.

Decision flowchart:

```text
Does the terminal render improperly?
       |
       v
Does the redirected file have exact UTF-8 bytes?
   |-- No --> Check PrintStream/source encoding.
   |
   +-- Yes
        |
        v
Does the pipe capture have exact bytes?
   |-- No --> Check shell or intermediate layer.
   |
   +-- Yes
        |
        v
Are decoded code points right?
   |-- No --> Check consumer's decoder/charset.
   |
   +-- Yes
        |
        v
Is the glyph still wrong?
   |-- Yes --> Check terminal, font, and text shaping.
   +-- No --> Data path verified.
```

## 10. Exercises and Completion Criteria

1. Compile `StdoutTransportProbe` with `javac -encoding UTF-8`.
2. Run `--info` and record the default charset, stdout/stderr charsets, and console charset if available.
3. Run `--text` and `--raw-utf8` directly in the terminal; describe any differences.
4. Redirect both modes to separate files and inspect bytes with `Format-Hex` on Windows or `xxd`/`od` on Linux.
5. Pipe both modes into `--capture`. Compare `MATCH_EXPECTED_UTF8`, `UTF8_DECODE`, and `CODE_POINTS`.
6. On Windows, run the raw-byte test in `cmd.exe`; if testing PowerShell, record the version and compare against CMD.
7. Run `--stderr-text` with `2>` redirection and compare file bytes against `STDERR_CHARSET`; explain why merging stderr into stdout corrupts payload comparison.
8. If the terminal renders improperly while both file and pipe contain exact bytes, try a different terminal/font and check glyph fallback.

**Completion criteria:** you can distinguish the JVM charset from `PrintStream`'s charset; verify stdout bytes across terminal, file redirection, and native pipes; recognize when a PowerShell shell transforms native output; and isolate bugs to producer, shell/consumer, or font layer. This skill continues to apply on modern JDKs, especially where Java 18's default UTF-8 interacts with external tools and environments.

### References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): Java 18+ default charset and console-related caveats.
- [Java SE PrintStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html): `charset()` and how streams encode characters.
- [Java SE Console](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Console.html): console charset.
- [PowerShell 7.4 — native command byte stream redirection](https://learn.microsoft.com/en-us/powershell/scripting/whats-new/what's-new-in-powershell-74): change preserving byte streams when redirecting native output.
- [Windows Format-Hex](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/format-hex): displaying file bytes in hex.
